"""Short messages sent one after another get one answer (JOIN_MESSAGES_S)."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from leadagent.channels.base import InboundMessage
from leadagent.container import Container
from leadagent.core.service import accept_inbound
from leadagent.crm.mock import MockCRM
from leadagent.db.models import Message
from leadagent.llm.scripted import ScriptedLLM, make_output
from leadagent.worker import Worker
from tests.conftest import sent


async def write(c: Container, *texts: str, chat: str = "q1", start: int = 0) -> None:
    for i, text in enumerate(texts, start):
        kind = "unsupported" if text == "[file]" else "text"
        await accept_inbound(c.sessionmaker, c.queue, InboundMessage(channel="telegram", chat_id=chat, message_id=f"{chat}-{i}",
                                                                     text="" if kind != "text" else text, kind=kind))


async def work(c: Container) -> Worker:
    worker = Worker(c)
    while (got := await c.queue.get(timeout=0.05)) is not None:
        await worker.process(got[0])
        await c.queue.ack(got[1])
    return worker


@pytest.fixture
def quick(container: Container) -> Container:
    container.settings.join_messages_s = 0.15
    return container


async def test_burst_gets_one_answer_with_all_the_data(quick: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Принял.", intent="buy", product_category="radiators", product_details="радиатор 10 секций", quantity="2 шт")]
    await write(quick, "радиатор", "10 секций", "2 штуки")
    worker = await work(quick)
    assert len(llm.calls) == 1 and len(sent(quick)) == 1 and worker.failed == 0
    assert "радиатор\n10 секций\n2 штуки" in llm.calls[0][-1].content
    async with quick.sessionmaker() as s:
        rows = [(m.kind, m.body, m.processed_at is not None) for m in (await s.execute(
            select(Message).where(Message.direction == "in").order_by(Message.created_at))).scalars()]
    assert rows == [("joined", "радиатор", True), ("joined", "10 секций", True), ("text", "радиатор\n10 секций\n2 штуки", True)]


async def test_joined_messages_are_not_shown_twice(quick: Container, llm: ScriptedLLM, crm: MockCRM) -> None:
    llm.answers = [make_output("Принял.", intent="buy", product_category="radiators"), make_output("Хорошо.", intent="buy")]
    await write(quick, "радиатор", "10 секций")
    await work(quick)
    await write(quick, "Позовите менеджера", start=5)
    await work(quick)
    lead = next(iter(crm.leads.values()))
    assert str(lead).count("10 секций") == 1


async def test_message_after_the_pause_is_answered_separately(quick: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Принял.", intent="buy", product_category="radiators"), make_output("Хорошо.", intent="buy", city="Астана")]
    await write(quick, "радиатор")
    await work(quick)
    await write(quick, "Астана", start=5)
    await work(quick)
    assert len(sent(quick)) == 2


async def test_file_and_other_chats_are_not_joined(quick: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Принял.", intent="buy", product_category="radiators")] * 2
    await write(quick, "нужен радиатор", "[file]")
    await write(quick, "и мне радиатор", chat="q2")
    await work(quick)
    async with quick.sessionmaker() as s:
        assert not (await s.execute(select(Message.id).where(Message.kind == "joined"))).all()


async def test_switched_off_by_default(container: Container, llm: ScriptedLLM) -> None:
    assert container.settings.join_messages_s == 0
    llm.answers = [make_output("Принял.", intent="buy", product_category="radiators")] * 2
    await write(container, "радиатор", "10 секций")
    await work(container)
    assert len(sent(container)) == 2


async def test_failed_burst_is_tried_again_as_a_whole(quick: Container, llm: ScriptedLLM, monkeypatch: pytest.MonkeyPatch) -> None:
    real, seen = quick.engine.handle_message, []

    async def flaky(message_id, *pause):  # type: ignore[no-untyped-def]
        seen.append(message_id)
        if len(seen) == 1:
            raise RuntimeError("database is gone")
        return await real(message_id, *pause)

    monkeypatch.setattr(quick.engine, "handle_message", flaky)
    llm.answers = [make_output("Принял.", intent="buy", product_category="radiators")]
    await write(quick, "радиатор", "10 секций")
    worker = await work(quick)
    assert len(sent(quick)) == 1 and worker.failed == 0
