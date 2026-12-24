"""Messages are not lost and one customer does not stop the others."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from sqlalchemy import select
from sqlalchemy.exc import DataError

from leadagent.channels.base import CollectingSender, InboundMessage, OutboundMessage
from leadagent.channels.telegram import TelegramClient, TelegramError, TelegramPoller
from leadagent.container import Container
from leadagent.core.notify import ManagerNotifier
from leadagent.core.service import accept_inbound, store_inbound
from leadagent.core.textutil import find_phone
from leadagent.crm.mock import MockCRM
from leadagent.db.models import Contact, Message
from leadagent.llm.scripted import ScriptedLLM, make_output
from leadagent.queue import PROCESSING_KEY, QUEUE_KEY, RedisQueue
from leadagent.worker import Worker

API = "https://api.telegram.org/botTOKEN"


def update(n: int, text: str = "Нужен котёл", chat: int = 1, first: str = "Ерлан", last: str = "") -> dict[str, Any]:
    return {"update_id": n, "message": {"message_id": n, "date": 1, "text": text, "chat": {"id": chat, "type": "private"},
                                        "from": {"id": chat, "first_name": first, "last_name": last}}}


class PollingRedisQueue(RedisQueue):
    """The blocking read of fakeredis stops the whole event loop, so the test polls instead."""

    async def get(self, timeout: float = 5.0) -> tuple[dict[str, Any], str] | None:
        raw = await self.redis.lmove(QUEUE_KEY, PROCESSING_KEY, "RIGHT", "LEFT")
        if raw is None:
            await asyncio.sleep(0.01)
            return None
        return json.loads(raw), raw


def redis_queue() -> RedisQueue:
    import fakeredis

    return PollingRedisQueue(fakeredis.FakeAsyncRedis(decode_responses=True))


@respx.mock
async def test_customer_who_blocked_the_bot_does_not_stop_the_others(tmp_path: Path) -> None:
    respx.post(f"{API}/getUpdates").mock(return_value=httpx.Response(200, json={
        "ok": True, "result": [update(5, "/help", chat=1), update(6, "Нужен котёл", chat=2)]}))
    seen: list[str] = []

    async def handle(m: InboundMessage) -> None:
        if m.chat_id == "1":
            raise TelegramError("sendMessage: 403 Forbidden: bot was blocked by the user", code=403)
        seen.append(m.chat_id)

    poller = TelegramPoller(TelegramClient("TOKEN"), handle, poll_timeout=1, offset_file=str(tmp_path / "o"))
    await poller.poll_once()
    assert seen == ["2"] and poller.offset == 7


@respx.mock
async def test_outage_waits_and_a_bad_update_is_skipped_after_a_few_attempts(tmp_path: Path) -> None:
    respx.post(f"{API}/getUpdates").mock(return_value=httpx.Response(200, json={"ok": True, "result": [update(5)]}))
    error: list[Exception] = [OSError("database is down")]

    async def handle(m: InboundMessage) -> None:
        raise error[0]

    poller = TelegramPoller(TelegramClient("TOKEN"), handle, poll_timeout=1, offset_file=str(tmp_path / "o"))
    for _ in range(6):
        with pytest.raises(OSError):
            await poller.poll_once()
    assert poller.offset is None  # nothing is lost while the database is down
    poller._failures.clear()
    error[0] = DataError("insert", {}, Exception("value too long"))
    for _ in range(2):
        with pytest.raises(DataError):
            await poller.poll_once()
    await poller.poll_once()
    assert poller.offset == 6


@respx.mock
async def test_telegram_requests_have_a_time_limit() -> None:
    route = respx.post(f"{API}/sendMessage").mock(return_value=httpx.Response(200, json={"ok": True, "result": {}}))
    await TelegramClient("TOKEN").call("sendMessage", {})
    limits = route.calls[0].request.extensions["timeout"]
    assert limits["read"] and limits["connect"]


async def test_long_profile_name_is_cut(container: Container) -> None:
    async with container.sessionmaker() as s:
        await store_inbound(s, InboundMessage(channel="telegram", chat_id="9", message_id="9:1", text="x", name="Я" * 129))
        await s.commit()
        assert len((await s.execute(select(Contact.name))).scalar_one() or "") == 120


async def test_stopped_worker_leaves_the_job_for_the_next_start(container: Container, llm: ScriptedLLM) -> None:
    container.queue = redis_queue()
    started = asyncio.Event()
    real = container.engine.handle_message

    async def slow(message_id: Any) -> Any:
        started.set()
        await asyncio.sleep(60)

    container.engine.handle_message = slow  # type: ignore[method-assign]
    await accept_inbound(container.sessionmaker, container.queue,
                         InboundMessage(channel="telegram", chat_id="1", message_id="1:1", text="Нужен котёл"))
    worker = Worker(container)
    task = asyncio.create_task(worker.run())
    await asyncio.wait_for(started.wait(), 5)
    worker.stop()
    await asyncio.wait_for(task, 5)

    container.engine.handle_message = real  # type: ignore[method-assign]
    llm.answers = [make_output("Какой котёл нужен?", intent="buy", product_category="boilers")]
    again = Worker(container)
    task = asyncio.create_task(again.run())
    for _ in range(100):
        await asyncio.sleep(0.05)
        if again.processed:
            break
    again.stop()
    await asyncio.wait_for(task, 5)
    assert len(container.senders["telegram"].sent) == 1  # type: ignore[attr-defined]


async def test_worker_survives_a_queue_outage(container: Container, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("leadagent.worker.QUEUE_RETRY_S", 0.01)
    calls = 0

    async def get(timeout: float = 0) -> None:
        nonlocal calls
        calls += 1
        if calls < 3:
            raise ConnectionError("redis is restarting")
        await asyncio.sleep(0.01)

    container.queue.get = get  # type: ignore[method-assign,assignment]
    worker = Worker(container)
    task = asyncio.create_task(worker._loop())
    await asyncio.sleep(0.2)
    worker.stop()
    await asyncio.wait_for(task, 2)
    assert calls > 3


async def test_message_stored_while_the_queue_was_down_is_answered_later(container: Container) -> None:
    async def broken(job: dict[str, Any]) -> None:
        raise ConnectionError

    put, container.queue.put = container.queue.put, broken  # type: ignore[method-assign]
    with pytest.raises(ConnectionError):
        await accept_inbound(container.sessionmaker, container.queue,
                             InboundMessage(channel="telegram", chat_id="1", message_id="1:1", text="Нужен котёл"))
    container.queue.put = put  # type: ignore[method-assign]
    worker = Worker(container)
    assert await worker.requeue_unanswered() == 0  # too fresh: its job may still be on the way
    assert await worker.requeue_unanswered(min_age=timedelta(0)) == 1
    assert await worker.requeue_unanswered(min_age=timedelta(0)) == 0  # once, not every minute


async def test_failure_note_names_the_customer(container: Container) -> None:
    async with container.sessionmaker() as s:
        msg = await store_inbound(s, InboundMessage(channel="telegram", chat_id="77", message_id="77:1",
                                                    text="Нужны трубы", name="Ерлан"))
        await s.commit()
        assert isinstance(msg, Message)
        note = await Worker(container)._failure_note(msg.id)
    assert "Ерлан" in note and "Нужны трубы" in note and "77" in note


class OneBlocked(CollectingSender):
    async def send(self, msg: OutboundMessage) -> str | None:
        if msg.chat_id == "1":
            raise TelegramError("403", code=403)
        return await super().send(msg)


async def test_second_manager_gets_the_note_when_the_first_blocked_the_bot() -> None:
    sender = OneBlocked("telegram")
    n = ManagerNotifier(MockCRM(), sender, "1,2")
    await n.notify("Новый лид HOT")
    assert [m.chat_id for m in sender.sent] == ["2"]


async def test_deferred_notes_are_kept_until_somebody_gets_them() -> None:
    n = ManagerNotifier(MockCRM(), OneBlocked("telegram"), "1")
    n.deferred = ["заявка"]
    n.hours.is_open = lambda now=None: True  # type: ignore[method-assign,misc]
    assert await n.flush_deferred() == 0 and n.deferred == ["заявка"]


@pytest.mark.parametrize(("text", "phone"), [
    ("ТОО Монтаж, БИН 080140001234", None),
    ("ИИН 780101300123", None),
    ("БИН 080140001234, тел 87011234567", "+77011234567"),
    ("8 (701) 123-45-67", "+77011234567"),
    ("+7 701 123 45 67.", "+77011234567"),
])
def test_tax_number_is_not_a_phone(text: str, phone: str | None) -> None:
    assert find_phone(text) == phone
