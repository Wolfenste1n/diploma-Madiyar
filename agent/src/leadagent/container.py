"""Builds all components from settings. One container per process."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from leadagent.channels.base import ChannelSender, CollectingSender
from leadagent.config import Settings
from leadagent.core.crm_sync import CrmSyncService
from leadagent.core.engine import Engine
from leadagent.core.notify import ManagerNotifier
from leadagent.core.rules import Rules
from leadagent.core.turn import EngineOptions
from leadagent.crm.base import CRMAdapter
from leadagent.crm.mock import MockCRM
from leadagent.db.session import make_engine, make_sessionmaker
from leadagent.llm.base import LLMClient
from leadagent.llm.ollama import OllamaClient
from leadagent.queue import JobQueue, make_queue
from leadagent.retrieval.embed import Embedder, OllamaEmbedder
from leadagent.retrieval.retriever import Retriever
from leadagent.retrieval.store import KnowledgeStore

log = logging.getLogger(__name__)


@dataclass
class Container:
    settings: Settings
    db_engine: AsyncEngine
    sessionmaker: async_sessionmaker[AsyncSession]
    queue: JobQueue
    rules: Rules
    llm: LLMClient
    embedder: Embedder
    store: KnowledgeStore
    retriever: Retriever
    crm: CRMAdapter
    notifier: ManagerNotifier
    crm_sync: CrmSyncService
    senders: dict[str, ChannelSender]
    engine: Engine
    extra: dict[str, Any] = field(default_factory=dict)

    async def close(self) -> None:
        for obj in [self.llm, self.embedder, self.crm, self.store, *self.extra.values()]:
            closer = getattr(obj, "close", None)
            if closer is not None:
                try:
                    await closer()
                except Exception as exc:
                    log.debug("close failed for %s: %s", obj, exc)
        await self.queue.close()
        await self.db_engine.dispose()


def build_crm(settings: Settings) -> CRMAdapter:
    if settings.crm_adapter == "bitrix24":
        from leadagent.crm.bitrix24 import Bitrix24CRM

        return Bitrix24CRM(
            settings.bitrix24_webhook_url or "",
            originator_id=settings.bitrix24_originator_id,
            manager_user_id=settings.bitrix24_manager_user_id,
            source_id=settings.bitrix24_source_id,
            custom_fields=settings.bitrix24_custom_fields,
            status_map=settings.bitrix24_status_map,
            entity=settings.bitrix24_entity,
            deal_stage_map=settings.bitrix24_deal_stage_map,
        )
    return MockCRM(log_path=settings.mock_crm_path)


def build_senders(settings: Settings) -> tuple[dict[str, ChannelSender], dict[str, Any]]:
    senders: dict[str, ChannelSender] = {"test": CollectingSender("test")}
    extra: dict[str, Any] = {}
    if settings.telegram_bot_token:
        from leadagent.channels.telegram import TelegramClient, TelegramSender

        tg = TelegramClient(settings.telegram_bot_token, api_base=settings.telegram_api_base)
        senders["telegram"] = TelegramSender(tg)
        extra["telegram_client"] = tg
    if settings.whatsapp_token and settings.whatsapp_phone_number_id:
        from leadagent.channels.whatsapp import WhatsAppSender

        senders["whatsapp"] = WhatsAppSender(settings.whatsapp_token, settings.whatsapp_phone_number_id,
                                             api_version=settings.whatsapp_api_version,
                                             graph_base=settings.graph_api_base)
    return senders, extra


def build_container(settings: Settings, *, llm: LLMClient | None = None, embedder: Embedder | None = None,
                    store: KnowledgeStore | None = None, crm: CRMAdapter | None = None,
                    queue: JobQueue | None = None, senders: dict[str, ChannelSender] | None = None,
                    options: EngineOptions | None = None) -> Container:
    db_engine = make_engine(settings.database_url)
    sessionmaker = make_sessionmaker(db_engine)
    rules = Rules.load(settings.qualification_config)
    llm = llm or OllamaClient(
        settings.llm_base_url, settings.model_name, temperature=settings.temperature, top_p=settings.top_p,
        num_ctx=settings.num_ctx, num_predict=settings.num_predict, keep_alive=settings.llm_keep_alive,
        think=settings.llm_think, num_gpu=settings.llm_num_gpu,
    )
    embedder = embedder or OllamaEmbedder(settings.embed_base_url, settings.embed_model,
                                          on_cpu=settings.embed_on_cpu, timeout_s=settings.embed_timeout_s,
                                          keep_alive=settings.llm_keep_alive)
    # QDRANT_PATH (embedded local storage, e.g. on a laptop) wins over QDRANT_URL.
    store = store or KnowledgeStore.connect(url=None if settings.qdrant_path else settings.qdrant_url,
                                            path=settings.qdrant_path)
    retriever = Retriever(embedder, store, settings.kb_alias, top_k=settings.top_k, min_score=settings.min_score)
    crm = crm or build_crm(settings)
    extra: dict[str, Any] = {}
    if senders is None:
        senders, extra = build_senders(settings)
    notifier = ManagerNotifier(crm, senders.get("telegram"), settings.manager_telegram_chat_id, hours=rules.work_hours,
                               sessionmaker=sessionmaker)
    crm_sync = CrmSyncService(sessionmaker, crm, notifier, rules, max_attempts=settings.crm_max_attempts)
    options = options or EngineOptions(llm_timeout_s=settings.llm_timeout_s, llm_retries=settings.llm_retries,
                                       max_history=settings.max_history, analysis=settings.llm_analysis, max_reply_chars=settings.max_reply_chars,
                                       max_messages_per_hour=settings.max_messages_per_hour)
    engine = Engine(sessionmaker, llm, retriever, rules, senders, crm_sync, notifier, options,
                    model_digest=settings.model_digest, progressive_crm=settings.crm_sync_mode == "progressive")
    return Container(settings=settings, db_engine=db_engine, sessionmaker=sessionmaker,
                     queue=queue or make_queue(settings.redis_url), rules=rules, llm=llm, embedder=embedder,
                     store=store, retriever=retriever, crm=crm, notifier=notifier, crm_sync=crm_sync,
                     senders=senders, engine=engine, extra=extra)
