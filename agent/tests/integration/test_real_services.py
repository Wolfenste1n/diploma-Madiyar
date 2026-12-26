"""PostgreSQL, Redis and Qdrant are real here; the model server, the messenger and the CRM are stand-ins.

Needs TEST_DATABASE_URL, TEST_REDIS_URL and TEST_QDRANT_URL (GitHub Actions sets them), otherwise the tests are skipped."""

from __future__ import annotations

import asyncio
import os
import threading
import uuid
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from sqlalchemy import inspect, select, text

from leadagent.channels.base import CollectingSender, InboundMessage
from leadagent.container import Container, build_container
from leadagent.core.service import accept_inbound
from leadagent.crm.mock import MockCRM
from leadagent.db.migrate import downgrade, upgrade
from leadagent.db.models import Base, CrmSync, Lead, Message
from leadagent.queue import RedisQueue
from leadagent.retrieval.ingest import ingest
from leadagent.worker import Worker
from tests.conftest import ROOT, make_settings
from tests.integration.stand_in_ollama import serve

DB, REDIS, QDRANT = (os.environ.get(f"TEST_{n}_URL", "") for n in ("DATABASE", "REDIS", "QDRANT"))
pytestmark = pytest.mark.skipif(not (DB and REDIS and QDRANT), reason="TEST_DATABASE_URL, TEST_REDIS_URL and TEST_QDRANT_URL are needed")


@pytest.fixture
def model_server() -> Iterator[str]:
    server = serve(0, "127.0.0.1")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture
async def stack(tmp_path: Path, model_server: str) -> AsyncIterator[Container]:
    """The application as the service builds it: tables by the migrations, a new version of the knowledge base in Qdrant."""
    settings = make_settings(tmp_path, database_url=DB, redis_url=REDIS, qdrant_url=QDRANT, kb_alias=f"kb_test_{uuid.uuid4().hex[:6]}",
                             llm_base_url=model_server, embed_base_url=model_server, join_messages_s=0.3, crm_sync_mode="progressive")
    c = build_container(settings, crm=MockCRM(), senders={"telegram": CollectingSender("telegram")})
    async with c.db_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
    await asyncio.to_thread(upgrade, "head", database_url=DB)
    assert isinstance(c.queue, RedisQueue)
    await c.queue.redis.flushdb()
    yield c
    for name in await c.store.collections("kb_v"):
        await c.store.delete_collection(name)
    async with c.db_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
    await c.close()


async def load(c: Container, version: str) -> str:
    report = await ingest(c.settings.kb_dir, c.store, c.embedder, alias=c.settings.kb_alias, categories=c.rules.categories, top_k=3,
                          min_pass_rate=0.5, version=version)
    assert report.ok and report.collection, report.errors
    return report.collection


async def write(c: Container, text: str, n: int) -> None:
    await accept_inbound(c.sessionmaker, c.queue, InboundMessage(channel="telegram", chat_id="7001", message_id=f"7001:{n}", text=text, name="Проверка"))


async def work(c: Container) -> Worker:
    worker = Worker(c)
    while (got := await c.queue.get(timeout=1)) is not None:
        await worker.process(got[0])
        await c.queue.ack(got[1])
    return worker


async def test_migrations_make_the_tables_of_the_models_and_can_be_undone(stack: Container) -> None:
    async with stack.db_engine.connect() as conn:
        tables = await conn.run_sync(lambda sync: set(inspect(sync).get_table_names()))
        columns = await conn.run_sync(lambda sync: {t: {col["name"] for col in inspect(sync).get_columns(t)} for t in Base.metadata.tables})
    assert set(Base.metadata.tables) <= tables
    for name, table in Base.metadata.tables.items():
        assert {col.name for col in table.columns} == columns[name], name
    await asyncio.to_thread(downgrade, "base", database_url=DB)
    async with stack.db_engine.connect() as conn:
        assert await conn.run_sync(lambda sync: set(inspect(sync).get_table_names())) <= {"alembic_version"}


async def test_new_price_list_goes_live_in_one_step(stack: Container) -> None:
    first = await load(stack, "one")
    found = await stack.retriever.search("биметаллический радиатор 8 секций")
    assert any("биметаллический" in c.text for c in found)
    second = await load(stack, "two")
    assert first != second and await stack.store.alias_target(stack.settings.kb_alias) == second
    assert set(await stack.store.collections("kb_v")) >= {first, second}  # the earlier version is kept for a return
    assert (await stack.retriever.health())["status"] == "ok"


async def test_messages_travel_from_the_intake_to_the_card(stack: Container) -> None:
    await load(stack, "dialogue")
    crm = stack.crm
    assert isinstance(crm, MockCRM)
    turns = ["Здравствуйте, нужен алюминиевый радиатор на 10 секций", "4 штуки", "Астана", "завтра", "8 701 000 00 01"]
    for n, line in enumerate(turns):
        await write(stack, line, n)
        assert (await work(stack)).failed == 0
    for n in range(len(turns), len(turns) + 4):  # what the profile still asks, then the confirmation
        async with stack.sessionmaker() as s:
            if (await s.execute(select(CrmSync.status))).scalars().all() and any("принята" in t.text.lower() for t in stack.senders["telegram"].sent):  # type: ignore[attr-defined]
                break
        await write(stack, "Да, всё верно", n)
        await work(stack)
    async with stack.sessionmaker() as s:
        lead = (await s.execute(select(Lead))).scalars().one()
        assert (await s.execute(select(CrmSync.status))).scalars().one() == "ok"
        assert not (await s.execute(select(Message.id).where(Message.direction == "in", Message.processed_at.is_(None)))).all()
    assert "10 секций" in lead.fields["product_details"] and lead.fields["city"] == "Астана" and lead.fields["phone"] == "+77010000001"
    assert len(crm.leads) == 1


async def test_quick_messages_are_joined_while_the_model_works(stack: Container) -> None:
    await load(stack, "burst")
    await write(stack, "радиатор", 0)
    task = asyncio.create_task(work(stack))
    await asyncio.sleep(0.1)
    await write(stack, "10 секций", 1)
    await task
    async with stack.sessionmaker() as s:
        kinds = sorted((await s.execute(select(Message.kind).where(Message.direction == "in"))).scalars())
    assert kinds == ["joined", "text"]


async def test_job_of_a_killed_worker_is_done_after_the_restart(stack: Container) -> None:
    await load(stack, "restart")
    await write(stack, "нужен радиатор на 10 секций", 0)
    assert await stack.queue.get(timeout=1) is not None  # taken, but never finished
    assert await stack.queue.get(timeout=1) is None
    assert isinstance(stack.queue, RedisQueue) and await stack.queue.recover() == 1
    await work(stack)
    async with stack.sessionmaker() as s:
        assert not (await s.execute(select(Message.id).where(Message.direction == "in", Message.processed_at.is_(None)))).all()


def test_example_files_are_there() -> None:
    assert (ROOT / "data" / "kb_demo" / "price_list.csv").is_file()
