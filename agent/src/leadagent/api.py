"""HTTP API: health, test chat, WhatsApp webhook, knowledge-base reload, manager actions, metrics."""

from __future__ import annotations

import hmac
import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text

from leadagent.channels.base import InboundMessage
from leadagent.channels.whatsapp import parse_echoes, parse_webhook, verify_signature, verify_subscription
from leadagent.config import Settings, get_settings
from leadagent.container import Container, build_container
from leadagent.core.manager_access import LoginAlarm
from leadagent.core.service import accept_inbound, store_inbound
from leadagent.core.state_machine import InvalidTransition
from leadagent.db.models import Contact, Conversation, CrmSync, Handoff, KbDocument, Lead, LlmTrace
from leadagent.db.session import create_all
from leadagent.retrieval.ingest import ingest
from leadagent.timeutil import utcnow

log = logging.getLogger(__name__)
STATIC = Path(__file__).parent / "static"


class ChatRequest(BaseModel):
    chat_id: str = Field(default="demo", max_length=64)
    text: str = Field(min_length=1, max_length=4000)
    name: str | None = Field(default=None, max_length=120)


class ReplyRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


def _counts(result: Any) -> dict[str, int]:
    return {str(k): int(v) for k, v in result.all()}


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    settings = settings or get_settings()
    if settings.app_env == "prod" and (len(settings.admin_token) < 16 or settings.admin_token.startswith("change-me")):
        raise RuntimeError("set ADMIN_TOKEN in .env to a long random value (openssl rand -hex 24)")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        c = container or build_container(settings)
        if settings.is_sqlite():
            await create_all(c.db_engine)
        app.state.c = c
        digest = getattr(c.llm, "model_digest", None)
        if digest is not None:
            try:
                found = await digest()
                c.engine.model_digest = found
                if settings.model_digest and found and found != settings.model_digest:
                    log.error("model digest %s differs from MODEL_DIGEST %s", found, settings.model_digest)
            except Exception as exc:
                log.warning("cannot read model digest: %s", exc)
        yield
        if container is None:
            await c.close()

    app = FastAPI(title="LeadAgent", version="0.4.0", lifespan=lifespan)

    def get_c(request: Request) -> Container:
        return request.app.state.c

    alarm = LoginAlarm()

    async def admin(request: Request, x_admin_token: str | None = Header(default=None)) -> None:
        # Compared in constant time: the time of the answer must not tell how much of the token is right.
        if not x_admin_token or not hmac.compare_digest(x_admin_token.encode(), settings.admin_token.encode()):
            if x_admin_token and (count := alarm.failed()):  # a request without a token is a mistake, not an attempt
                log.warning("%d requests with a wrong admin token within an hour", count)
                await get_c(request).notifier.notify(f"Неверный ключ администратора бота: {count} попыток за час. "
                                                     "Если это не вы, смените ADMIN_TOKEN на сервере.")
            raise HTTPException(status_code=401, detail="admin token required")

    # ------------------------------------------------------------------ health
    @app.head("/health", include_in_schema=False)
    @app.get("/health")
    async def health(c: Container = Depends(get_c), deep: bool = Query(default=False)) -> dict[str, Any]:
        parts: dict[str, Any] = {}
        try:
            async with c.sessionmaker() as s:
                await s.execute(text("SELECT 1"))
            parts["database"] = {"status": "ok"}
        except Exception as exc:
            parts["database"] = {"status": "down", "error": exc.__class__.__name__}
        parts["queue"] = {"status": "ok" if await c.queue.ping() else "down"}
        parts["llm"] = await c.llm.health()
        parts["knowledge_base"] = await c.retriever.health()
        if deep:
            parts["crm"] = await c.crm.health()
        critical = ("database", "queue", "llm")
        status = "ok" if all(parts[k].get("status") == "ok" for k in critical) else "degraded"
        return {"status": status, **parts}

    # ------------------------------------------------------------------ test chat
    @app.post("/chat", dependencies=[Depends(admin)])
    async def chat(req: ChatRequest, c: Container = Depends(get_c)) -> dict[str, Any]:
        inbound = InboundMessage(channel="test", chat_id=req.chat_id, message_id=uuid.uuid4().hex,
                                 text=req.text, name=req.name)
        async with c.sessionmaker() as s:
            msg = await store_inbound(s, inbound)
            await s.commit()
        assert msg is not None
        async with c.queue.lock(str(msg.conversation_id)):
            result = await c.engine.handle_message(msg.id)
        return {
            "reply": result.reply, "state": result.state, "ask_phone": result.ask_phone,
            "lead": result.fields, "qualification": result.qualification, "missing_fields": result.missing,
            "handoff_reason": result.handoff_reason, "flags": result.flags,
            "conversation_id": str(result.conversation_id), "trace_id": str(result.trace_id) if result.trace_id else None,
            "latency_ms": result.latency_ms,
        }

    # ------------------------------------------------------------------ WhatsApp
    @app.get("/webhooks/whatsapp")
    async def wa_verify(request: Request) -> PlainTextResponse:
        challenge = verify_subscription(dict(request.query_params), settings.whatsapp_verify_token)
        if challenge is None:
            raise HTTPException(status_code=403, detail="verification failed")
        return PlainTextResponse(challenge)

    @app.post("/webhooks/whatsapp")
    async def wa_webhook(request: Request, c: Container = Depends(get_c)) -> dict[str, Any]:
        raw = await request.body()
        if not verify_signature(settings.whatsapp_app_secret or "", raw, request.headers.get("X-Hub-Signature-256")):
            raise HTTPException(status_code=401, detail="bad signature")
        try:
            payload = await request.json()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="invalid JSON") from exc
        accepted = 0
        for chat_id, message_id, echo_text in parse_echoes(payload):
            # the manager answered from the WhatsApp Business app: the agent steps back in this chat
            await c.engine.manager_wrote_in_app("whatsapp", chat_id, echo_text, message_id)
        for inbound in parse_webhook(payload):
            if await accept_inbound(c.sessionmaker, c.queue, inbound):
                accepted += 1
                sender = c.senders.get("whatsapp")
                if sender is not None:
                    await sender.typing(inbound.chat_id, reply_to=inbound.message_id)
        return {"status": "ok", "accepted": accepted}

    # ------------------------------------------------------------------ knowledge base
    @app.post("/kb/reload", dependencies=[Depends(admin)])
    async def kb_reload(c: Container = Depends(get_c)) -> dict[str, Any]:
        report = await ingest(settings.kb_dir, c.store, c.embedder, alias=settings.kb_alias,
                              categories=c.rules.categories, top_k=settings.top_k)
        if report.ok:
            c.retriever.clear_cache()
            async with c.sessionmaker() as s:
                for src in report.sources:
                    s.add(KbDocument(source=src["source"], version=report.collection or "",
                                     checksum=src["checksum"], collection=report.collection or "",
                                     chunks=report.products + report.faq))
                await s.commit()
        return report.as_dict()

    # ------------------------------------------------------------------ manager actions
    @app.get("/conversations", dependencies=[Depends(admin)])
    async def conversations(state: str | None = None, limit: int = 50, c: Container = Depends(get_c)) -> list[dict[str, Any]]:
        async with c.sessionmaker() as s:
            q = (select(Conversation, Contact, Lead).join(Contact, Contact.id == Conversation.contact_id)
                 .outerjoin(Lead, Lead.conversation_id == Conversation.id)
                 .order_by(Conversation.updated_at.desc()).limit(min(limit, 200)))
            if state:
                q = q.where(Conversation.state == state)
            rows = (await s.execute(q)).all()
        return [{"id": str(conv.id), "state": conv.state, "channel": ct.channel, "name": ct.name,
                 "phone": ct.phone, "qualification": lead.qualification if lead else None,
                 "fields": lead.fields if lead else {}, "updated_at": conv.updated_at.isoformat()}
                for conv, ct, lead in rows]

    @app.post("/handoff/{conversation_id}/release", dependencies=[Depends(admin)])
    async def release(conversation_id: uuid.UUID, c: Container = Depends(get_c)) -> dict[str, str]:
        try:
            state = await c.engine.release(conversation_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="conversation not found") from exc
        except InvalidTransition as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return {"state": state}

    @app.post("/handoff/{conversation_id}/reply", dependencies=[Depends(admin)])
    async def manager_reply(conversation_id: uuid.UUID, req: ReplyRequest, c: Container = Depends(get_c)) -> dict[str, str]:
        try:
            await c.engine.manager_reply(conversation_id, req.text)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="conversation not found") from exc
        return {"status": "sent"}

    # ------------------------------------------------------------------ metrics
    @app.get("/metrics", dependencies=[Depends(admin)])
    async def metrics(c: Container = Depends(get_c), hours: int = 24) -> dict[str, Any]:
        since = utcnow() - timedelta(hours=hours)
        async with c.sessionmaker() as s:
            states = _counts(await s.execute(select(Conversation.state, func.count()).group_by(Conversation.state)))
            classes = _counts(await s.execute(select(Lead.qualification, func.count()).group_by(Lead.qualification)))
            reasons = _counts(await s.execute(
                select(Handoff.reason, func.count()).where(Handoff.created_at >= since).group_by(Handoff.reason)))
            sync = _counts(await s.execute(select(CrmSync.status, func.count()).group_by(CrmSync.status)))
            traces = (await s.execute(
                select(LlmTrace.latency_ms, LlmTrace.schema_valid, LlmTrace.attempts, LlmTrace.flags)
                .where(LlmTrace.created_at >= since))).all()
        lat = sorted(t.latency_ms for t in traces)
        flags: dict[str, int] = {}
        for t in traces:
            for f in t.flags or []:
                key = f.split(":")[0] + (":" + f.split(":")[1] if f.startswith("blocked:") else "")
                flags[key] = flags.get(key, 0) + 1
        return {
            "window_hours": hours,
            "conversations_by_state": states,
            "leads_by_class": classes,
            "handoffs_by_reason": reasons,
            "crm_sync_by_status": sync,
            "llm_calls": len(traces),
            "schema_valid_rate": round(sum(1 for t in traces if t.schema_valid) / len(traces), 3) if traces else None,
            "first_try_rate": round(sum(1 for t in traces if t.attempts == 1 and t.schema_valid) / len(traces), 3) if traces else None,
            "latency_ms_p50": lat[len(lat) // 2] if lat else None,
            "latency_ms_p95": lat[min(len(lat) - 1, int(len(lat) * 0.95))] if lat else None,
            "flags": flags,
        }

    # ------------------------------------------------------------------ demo page
    if settings.demo_ui:
        @app.get("/", response_class=HTMLResponse)
        async def demo() -> str:
            return (STATIC / "demo.html").read_text(encoding="utf-8")

    return app

