"""Defects found by the review of 27 December 2026: a locked conversation, lost text, the pause after joined messages,
the count of messages, words about time and words of complaint."""

from __future__ import annotations

import asyncio
import os
import time
from typing import Any

import pytest
from sqlalchemy import select

from leadagent.channels.base import InboundMessage
from leadagent.container import Container
from leadagent.core import spelling
from leadagent.core.customer_commands import handle_customer_command
from leadagent.core.manager_commands import handle_command
from leadagent.core.rules import Rules
from leadagent.core.service import CustomerStillWriting, Pause, accept_inbound
from leadagent.db.models import Conversation, Lead, Message
from leadagent.llm.scripted import ScriptedLLM, make_output
from leadagent.worker import Worker
from tests.conftest import ROOT, say, sent
from tests.unit.test_quick_messages import work, write

needs_postgres = pytest.mark.skipif("postgresql" not in os.environ.get("TEST_DATABASE_URL", ""), reason="needs PostgreSQL")
RULES = Rules.load(str(ROOT / "profiles" / "technical_insulation" / "qualification.yaml"))


def slow_model(c: Container, delay: float) -> ScriptedLLM:
    llm = c.engine.llm
    assert isinstance(llm, ScriptedLLM)
    llm.responder = lambda _: make_output("Принял.", intent="buy", product_category="radiators")
    real = llm.generate

    async def generate(*a: Any, **k: Any) -> Any:
        await asyncio.sleep(delay)
        return await real(*a, **k)

    llm.generate = generate  # type: ignore[method-assign]
    return llm


async def second_turn(c: Container) -> tuple[asyncio.Task[Worker], str]:
    """A dialogue in which the model works on the second message now."""
    c.engine.options.max_messages_per_hour = 60
    slow_model(c, 0)
    await write(c, "нужен радиатор")
    await work(c)
    slow_model(c, 1.0)
    await write(c, "хочу алюминиевый на 10 секций", start=1)
    task = asyncio.create_task(work(c))
    await asyncio.sleep(0.4)
    async with c.sessionmaker() as s:
        return task, str((await s.execute(select(Conversation.id))).scalars().one())[:8]


async def test_answer_of_the_manager_does_not_wait_for_the_model(container: Container) -> None:
    task, code = await second_turn(container)
    started = time.perf_counter()
    assert "Отправлено" in await handle_command(f"/r {code} Это менеджер", container.sessionmaker, container.engine)
    assert time.perf_counter() - started < 0.4
    await task
    async with container.sessionmaker() as s:
        conv = (await s.execute(select(Conversation))).scalars().one()
        assert conv.state == "Handoff" and not conv.auto_reply
        assert len((await s.execute(select(Message.id).where(Message.kind == "manager"))).all()) == 1


@pytest.mark.parametrize("command", ["/stop", "/new"])
async def test_commands_do_not_wait_for_the_model(container: Container, command: str) -> None:
    task, _ = await second_turn(container)
    started = time.perf_counter()
    await handle_customer_command(InboundMessage(channel="telegram", chat_id="q1", message_id="c", text=command), container.sessionmaker, container.engine)
    assert time.perf_counter() - started < 0.4
    await task


async def test_other_customers_are_stored_while_the_model_works(container: Container) -> None:
    task, _ = await second_turn(container)
    started = time.perf_counter()
    await write(container, "привет", chat="other")
    assert time.perf_counter() - started < 0.4  # SQLite: no open write while the model works
    await task


async def test_long_text_in_two_messages_is_kept(container: Container) -> None:
    """Telegram cuts a text of more than 4096 characters into several messages."""
    container.settings.join_messages_s = 0.15
    slow_model(container, 0)
    await write(container, ("радиатор " * 440).strip(), "труба " * 500 + "мой номер 8 701 000 00 01")
    await work(container)
    async with container.sessionmaker() as s:
        assert (await s.execute(select(Lead))).scalars().one().fields["phone"] == "+77010000001"


@needs_postgres
async def test_pause_is_counted_by_the_last_text(container: Container) -> None:
    container.settings.join_messages_s = 1.0
    slow_model(container, 0.05)
    await write(container, "почём радиатор?")
    task = asyncio.create_task(work(container))
    await asyncio.sleep(0.3)
    await write(container, "10 секций", start=1)
    await asyncio.sleep(0.7)
    await write(container, "4 штуки", start=2)
    await task
    await work(container)
    assert len(sent(container)) == 1


async def test_joined_lines_are_one_message_of_the_limit(container: Container) -> None:
    container.settings.join_messages_s = 0.15
    container.engine.options.max_messages_per_hour = 3
    llm = slow_model(container, 0)
    await write(container, "радиатор", "10 секций", "2 штуки", "Астана")
    await work(container)
    assert len(llm.calls) == 1


async def test_limit_is_told_once_when_the_channel_is_down(container: Container) -> None:
    container.engine.options.max_messages_per_hour = 1
    slow_model(container, 0)
    await say(container, "радиатор")

    async def down(_: Any) -> None:
        raise RuntimeError("channel is down")

    container.senders["telegram"].send = down  # type: ignore[assignment, method-assign]
    notes = len(container.notifier.sent)
    for i in range(3):
        await say(container, f"ещё {i}")
    assert len([n for n in container.notifier.sent[notes:] if "сообщений за час" in n]) == 1


async def test_stop_and_errors_of_a_cancelled_model(container: Container) -> None:
    message_id = await accept_inbound(container.sessionmaker, container.queue, InboundMessage(channel="telegram", chat_id="z", message_id="1", text="радиатор"))
    assert message_id is not None
    async with container.sessionmaker() as s:
        msg = await s.get(Message, message_id)
    assert msg is not None
    await write(container, "ещё", chat="z", start=5)

    async def ends_badly() -> None:
        try:
            await asyncio.sleep(5)
        except asyncio.CancelledError:
            raise RuntimeError("closing failed") from None

    with pytest.raises(CustomerStillWriting):
        await Pause(container.sessionmaker, message_id, msg.created_at, 5.0).during(ends_badly())

    async def ends_slowly() -> None:
        try:
            await asyncio.sleep(5)
        except asyncio.CancelledError:
            await asyncio.sleep(0.5)
            raise

    task = asyncio.create_task(Pause(container.sessionmaker, message_id, msg.created_at, 5.0).during(ends_slowly()))
    await asyncio.sleep(0.2)
    task.cancel()  # the worker is stopped
    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.parametrize(("typed", "read"), [
    ("prochno li derzhit, nado znat", "прочно"), ("nuzhny vhodnye dveri", "входн"), ("nado uteplit' v angare", "ангаре"), ("nado chetvert' kuba", "четверть"),
    ("nachali stroit', nado uteplitel'", "начали"), ("qashan kelesiz? kerek", "келесіз"), ("nado po vygodnoi tsene, vygodnye est'?", "выгодн")])
def test_ordinary_words_are_not_words_about_time(typed: str, read: str) -> None:
    assert read in spelling.readable(typed)


def test_long_latin_texts_do_not_stop_the_worker() -> None:
    text = ("nado uteplitel dlya fasada doma bazaltovyi kolichestvo priblizitelno dvadcat kvadratov dostavka gorod karaganda " * 40)[:4000]
    started = time.perf_counter()
    for _ in range(30):  # the history of one dialogue
        spelling.readable(text, True)
    assert time.perf_counter() - started < 3


@pytest.mark.parametrize("text", [
    "Купили дом, подвал мокрый, чем изолировать?", "Доставка в Астану есть? Крыша порвана, надо срочно мембрану", "Пришёл дождь, стены мокрые, нужен новый утеплитель",
    "Нужна доставка на объект, фасад оборван ветром", "Кеше алған едім, енді ылғалға төзімді мембрана керек", "Біз үй алдық, жертөле ылғал, не істейміз?",
    "Бастығыма айтып көремін, бағасын жазып жіберіңіз", "Директору скажу, он решит, пришлите цену", "Меня зовут Хамиль, нужен утеплитель",
    "Мне никто не ответил про толщину, подскажите", "Подешевле можно посмотреть варианты?", "Кровля с уступом в центре, нужна мембрана", "Счёт не нужен, оплачу наличными"])
def test_ordinary_phrases_do_not_call_the_manager(text: str) -> None:
    assert RULES.handoff_reason(spelling.readable(text)) is None
