from __future__ import annotations

import asyncio
import os
from pathlib import Path

import pytest
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import create_async_engine

from leadagent.queue import MemoryQueue, RedisQueue


@pytest.fixture
async def redis_queue():  # type: ignore[no-untyped-def]
    url = os.environ.get("TEST_REDIS_URL")
    if url:
        q = RedisQueue.from_url(url)
        await q.redis.flushdb()
    else:
        import fakeredis

        q = RedisQueue(fakeredis.FakeAsyncRedis(decode_responses=True))
    yield q
    await q.close()


async def test_redis_queue_ack_and_recover(redis_queue: RedisQueue) -> None:
    q = redis_queue
    assert await q.ping()
    await q.put({"kind": "inbound", "message_id": "1"})
    await q.put({"kind": "inbound", "message_id": "2"})
    got = await q.get(timeout=1)
    assert got is not None and got[0]["message_id"] == "1"  # first in, first out
    await q.ack(got[1])
    got2 = await q.get(timeout=1)
    assert got2 is not None and got2[0]["message_id"] == "2"
    # the worker dies before ack: the job is still in the processing list
    assert await q.recover() == 1
    again = await q.get(timeout=1)
    assert again is not None and again[0]["message_id"] == "2"
    await q.ack(again[1])
    assert await q.get(timeout=1) is None


async def test_redis_lock_serialises_one_conversation(redis_queue: RedisQueue) -> None:
    order: list[str] = []

    async def job(name: str) -> None:
        async with redis_queue.lock("conv-1", ttl_s=5):
            order.append(f"{name}-in")
            await asyncio.sleep(0.05)
            order.append(f"{name}-out")

    await asyncio.gather(job("a"), job("b"))
    assert order in (["a-in", "a-out", "b-in", "b-out"], ["b-in", "b-out", "a-in", "a-out"])


async def test_memory_queue() -> None:
    q = MemoryQueue()
    await q.put({"message_id": "x"})
    got = await q.get(timeout=0.1)
    assert got is not None and got[0]["message_id"] == "x"
    assert await q.get(timeout=0.05) is None


# ----------------------------------------------------------------------------- migrations

ROOT = Path(__file__).resolve().parents[2]
TABLES = {"contact", "conversation", "message", "lead", "handoff", "crm_sync", "llm_trace", "kb_document"}


def _migrate(url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from leadagent.config import get_settings
    from leadagent.db import migrate

    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("LEADAGENT_ROOT", str(ROOT))
    get_settings.cache_clear()
    try:
        migrate.upgrade()
        migrate.downgrade("base")
        migrate.upgrade()
    finally:
        get_settings.cache_clear()


async def _tables(url: str) -> set[str]:
    engine = create_async_engine(url)
    async with engine.connect() as conn:
        names = await conn.run_sync(lambda c: set(inspect(c).get_table_names()))
    await engine.dispose()
    return names


async def test_migrations_sqlite(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    url = f"sqlite+aiosqlite:///{tmp_path}/m.db"
    await asyncio.to_thread(_migrate, url, monkeypatch)
    assert await _tables(url) >= TABLES


@pytest.mark.postgres
async def test_migrations_postgres(monkeypatch: pytest.MonkeyPatch) -> None:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    from sqlalchemy import text

    from leadagent.db.models import Base

    engine = create_async_engine(url)
    async with engine.begin() as conn:  # start from an empty database
        await conn.run_sync(Base.metadata.drop_all)
        await conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
    await engine.dispose()
    await asyncio.to_thread(_migrate, url, monkeypatch)
    assert await _tables(url) >= TABLES
