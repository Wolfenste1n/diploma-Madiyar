"""The model starts while the agent still waits for further quick messages (worker, Pause)."""

from __future__ import annotations

import asyncio
import os
import time
from typing import Any

import pytest
from sqlalchemy import select

from leadagent.container import Container
from leadagent.crm.mock import MockCRM
from leadagent.db.models import Lead, LlmTrace, Message
from leadagent.llm.base import ChatMessage, LLMResult
from leadagent.llm.scripted import ScriptedLLM, make_output
from leadagent.worker import Worker
from tests.conftest import sent
from tests.unit.test_quick_messages import write

needs_postgres = pytest.mark.skipif("postgresql" not in os.environ.get("TEST_DATABASE_URL", ""),
                                    reason="SQLite lets only one connection write, the agent waits first there")


class SlowLLM(ScriptedLLM):
    """An answer takes some time; a call that is given up is counted."""

    delay = 0.3
    cancelled = 0

    async def generate(self, messages: list[ChatMessage], schema: dict[str, Any] | None, timeout_s: float) -> LLMResult:
        self.calls.append(messages)
        try:
            await asyncio.sleep(self.delay)
        except asyncio.CancelledError:
            self.cancelled += 1
            raise
        self.calls.pop()
        return await super().generate(messages, schema, timeout_s)


@pytest.fixture
def slow(container: Container) -> SlowLLM:
    container.settings.join_messages_s = 0.3
    llm = SlowLLM()
    container.engine.llm = llm
    return llm


async def work(c: Container) -> Worker:
    worker = Worker(c)
    worker.early_start = True
    while (got := await c.queue.get(timeout=0.05)) is not None:
        await worker.process(got[0])
        await c.queue.ack(got[1])
    return worker


async def test_pause_and_model_run_at_the_same_time(container: Container, slow: SlowLLM) -> None:
    slow.answers = [make_output("Принял.", intent="buy", product_category="radiators")]
    await write(container, "радиатор")
    started = time.perf_counter()
    await work(container)
    assert len(sent(container)) == 1
    assert time.perf_counter() - started < 0.3 + 0.3 + 0.05 + 0.05  # one after another it is 0.6 s and the queue timeout


async def test_stored_burst_is_joined_at_once(container: Container, slow: SlowLLM) -> None:
    slow.answers = [make_output("Принял.", intent="buy", product_category="radiators", quantity="2 шт")]
    await write(container, "радиатор", "10 секций", "2 штуки")
    worker = await work(container)
    assert len(sent(container)) == 1 and len(slow.calls) == 1 and slow.cancelled == 0 and worker.failed == 0
    assert "радиатор\n10 секций\n2 штуки" in slow.calls[0][-1].content


async def test_answer_waits_for_the_end_of_the_pause(container: Container, slow: SlowLLM) -> None:
    slow.delay = 0
    slow.answers = [make_output("Принял.", intent="buy", product_category="radiators")]
    await write(container, "радиатор")
    started = time.perf_counter()
    await work(container)
    assert len(sent(container)) == 1 and time.perf_counter() - started >= 0.28


@needs_postgres
async def test_new_message_stops_the_model_and_nothing_of_the_first_run_is_left(container: Container, slow: SlowLLM, crm: MockCRM) -> None:
    slow.delay = 0.6
    slow.answers = [make_output("Принял.", intent="buy", product_category="radiators", product_details="радиатор 10 секций")]
    await write(container, "радиатор")
    task = asyncio.create_task(work(container))
    await asyncio.sleep(0.12)
    assert len(slow.calls) == 1  # the model works already
    await write(container, "10 секций", start=1)
    worker = await task
    assert slow.cancelled == 1 and worker.failed == 0
    assert len(sent(container)) == 1
    assert "радиатор\n10 секций" in slow.calls[-1][-1].content
    async with container.sessionmaker() as s:
        assert len((await s.execute(select(Lead.id))).all()) == 1
        assert len((await s.execute(select(LlmTrace.id))).all()) == 1
        kinds = sorted((await s.execute(select(Message.kind).where(Message.direction == "in"))).scalars())
    assert kinds == ["joined", "text"]


@needs_postgres
async def test_answer_without_the_model_waits_for_the_customer_too(container: Container, slow: SlowLLM) -> None:
    """"Позовите менеджера", "срочно": one note to the manager with both texts."""
    slow.answers = [make_output("Принял.", intent="buy")] * 2
    await write(container, "это ужас, верните деньги")
    task = asyncio.create_task(work(container))
    await asyncio.sleep(0.12)
    assert not container.notifier.sent and not sent(container)
    await write(container, "жду звонка", start=1)
    await task
    assert len(sent(container)) == 1


@needs_postgres
async def test_customer_who_never_stops_gets_an_answer(container: Container, slow: SlowLLM) -> None:
    slow.answers = [make_output("Принял.", intent="buy", product_category="radiators")] * 20
    await write(container, "радиатор")
    task = asyncio.create_task(work(container))
    for i in range(1, 9):  # 0.2 s apart, longer than three pauses in total
        await asyncio.sleep(0.2)
        await write(container, "ещё", start=i)
        if sent(container):
            break
    assert sent(container) or i == 8
    await task
    assert 1 <= len(sent(container)) <= 3


async def test_waits_first_on_sqlite(container: Container) -> None:
    assert Worker(container).early_start is not container.settings.is_sqlite()
