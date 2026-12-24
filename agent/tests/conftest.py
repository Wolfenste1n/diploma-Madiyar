from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Any

import pytest

from leadagent.channels.base import CollectingSender, InboundMessage
from leadagent.config import Settings
from leadagent.container import Container, build_container
from leadagent.core.engine import EngineOptions, TurnResult
from leadagent.core.service import store_inbound
from leadagent.crm.mock import MockCRM
from leadagent.db.models import Base
from leadagent.db.session import create_all
from leadagent.llm.scripted import ScriptedLLM
from leadagent.queue import MemoryQueue
from leadagent.retrieval.embed import HashEmbedder
from leadagent.retrieval.ingest import ingest
from leadagent.retrieval.store import KnowledgeStore

ROOT = Path(__file__).resolve().parents[1]


def make_settings(tmp_path: Path, **over: Any) -> Settings:
    base: dict[str, Any] = dict(
        app_env="test",
        # TEST_DATABASE_URL runs the same tests on PostgreSQL (each test starts from empty tables)
        crm_sync_mode="final",
        database_url=os.environ.get("TEST_DATABASE_URL") or f"sqlite+aiosqlite:///{tmp_path}/test.db",
        redis_url=None,
        qdrant_url=None,
        qdrant_path=None,
        admin_token="secret",
        qualification_config=str(ROOT / "config" / "qualification.yaml"),
        kb_dir=str(ROOT / "data" / "kb_demo"),
        mock_crm_path=None,
        min_score=0.05,
        telegram_bot_token=None,
        whatsapp_token=None,
        whatsapp_app_secret="app-secret",
        whatsapp_verify_token="verify-me",
        manager_telegram_chat_id=None,
    )
    base.update(over)
    return Settings(_env_file=None, **base)  # type: ignore[call-arg]


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return make_settings(tmp_path)


@pytest.fixture
def llm() -> ScriptedLLM:
    return ScriptedLLM()


@pytest.fixture
def crm() -> MockCRM:
    return MockCRM()


@pytest.fixture
async def container(settings: Settings, llm: ScriptedLLM, crm: MockCRM) -> Container:
    senders = {"test": CollectingSender("test"), "telegram": CollectingSender("telegram"),
               "whatsapp": CollectingSender("whatsapp")}
    c = build_container(settings, llm=llm, embedder=HashEmbedder(), store=KnowledgeStore.connect(),
                        crm=crm, queue=MemoryQueue(), senders=senders,
                        options=EngineOptions(llm_timeout_s=5, llm_retries=1))
    if not settings.is_sqlite():
        async with c.db_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
    await create_all(c.db_engine)
    report = await ingest(settings.kb_dir, c.store, c.embedder, alias=settings.kb_alias,
                          categories=c.rules.categories, top_k=3, min_pass_rate=0.0, version="test1")
    assert report.ok, report.errors
    # Most tests compare replies exactly; the first-message disclosure is tested separately.
    c.rules.messages["ai_disclosure"] = ""
    c.rules.messages["ai_disclosure_kk"] = ""
    yield c
    await c.close()


async def say(c: Container, text: str, chat: str = "u1", channel: str = "telegram",
              name: str | None = "Ерлан", kind: str = "text", phone: str | None = None,
              message_id: str | None = None) -> TurnResult:
    inbound = InboundMessage(channel=channel, chat_id=chat, message_id=message_id or uuid.uuid4().hex, text=text,
                             name=name, kind=kind, phone=phone)
    async with c.sessionmaker() as s:
        msg = await store_inbound(s, inbound)
        await s.commit()
    assert msg is not None
    return await c.engine.handle_message(msg.id)


def sent(c: Container, channel: str = "telegram") -> list[str]:
    sender = c.senders[channel]
    assert isinstance(sender, CollectingSender)
    return [m.text for m in sender.sent]
