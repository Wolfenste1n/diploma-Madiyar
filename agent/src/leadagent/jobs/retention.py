"""Deletes old message texts and model traces (NFR-04). Lead cards stay."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import delete, select

from leadagent.container import Container
from leadagent.core.state_machine import FINAL_STATES
from leadagent.db.models import Conversation, LlmTrace, Message
from leadagent.timeutil import utcnow


async def run_retention(c: Container, days: int | None = None, now: datetime | None = None) -> dict[str, int]:
    days = days if days is not None else c.settings.retention_days
    cut = (now or utcnow()) - timedelta(days=days)
    async with c.sessionmaker() as s:
        closed = select(Conversation.id).where(Conversation.state.in_([st.value for st in FINAL_STATES]))
        traces = await s.execute(delete(LlmTrace).where(LlmTrace.created_at < cut,
                                                        LlmTrace.conversation_id.in_(closed)))
        msgs = await s.execute(delete(Message).where(Message.created_at < cut, Message.conversation_id.in_(closed)))
        await s.commit()
    return {"messages_deleted": msgs.rowcount or 0, "traces_deleted": traces.rowcount or 0}  # type: ignore[attr-defined]
