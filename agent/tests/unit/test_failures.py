"""Failures seen in the run on real containers (DIP-72)."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from leadagent.channels.base import InboundMessage
from leadagent.container import Container
from leadagent.core.service import accept_inbound
from leadagent.worker import Worker


async def test_message_of_an_outage_is_answered_at_once(container: Container, monkeypatch: pytest.MonkeyPatch) -> None:
    """The queue is away when a message comes: it is stored without a job and found when the queue is back."""
    monkeypatch.setattr("leadagent.worker.QUEUE_RETRY_S", 0.01)
    queue, away = container.queue, True
    get, put = queue.get, queue.put

    async def broken_get(timeout: float = 5.0) -> Any:
        if away:
            raise ConnectionError("queue is down")
        return await get(0.05)

    async def broken_put(job: dict[str, Any]) -> None:
        if away:
            raise ConnectionError("queue is down")
        await put(job)

    monkeypatch.setattr(queue, "get", broken_get)
    monkeypatch.setattr(queue, "put", broken_put)
    worker, handled = Worker(container), []

    async def process(job: dict[str, Any]) -> None:
        handled.append(job["message_id"])

    monkeypatch.setattr(worker, "process", process)
    task = asyncio.create_task(worker._loop())
    await asyncio.sleep(0.05)
    with pytest.raises(ConnectionError):
        await accept_inbound(container.sessionmaker, queue, InboundMessage(channel="test", chat_id="1", message_id="m1", text="Нужен пеноплекс"))
    assert handled == []
    away = False
    for _ in range(100):
        await asyncio.sleep(0.02)
        if handled:
            break
    await asyncio.sleep(0.2)
    worker.stop()
    await task
    assert len(handled) == 1
