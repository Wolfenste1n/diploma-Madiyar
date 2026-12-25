"""Deletes old message texts and model traces, later also the personal data of the lead cards (NFR-04).

What was asked for and how it ended stays for statistics; who asked does not."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from leadagent.container import Container
from leadagent.core.state_machine import FINAL_STATES
from leadagent.db.models import Contact, Conversation, Lead, LlmTrace, ManagerNote, Message
from leadagent.timeutil import utcnow

PERSONAL_FIELDS = ("name", "phone", "company", "asks_terms", "wishes")  # the last two quote the customer


async def run_retention(c: Container, days: int | None = None, now: datetime | None = None) -> dict[str, int]:
    days = days if days is not None else c.settings.retention_days
    cut = (now or utcnow()) - timedelta(days=days)
    personal = c.settings.personal_data_days
    async with c.sessionmaker() as s:
        # Also chats nobody has closed (left with the manager or paused) when the customer is long gone.
        closed = select(Conversation.id).where(or_(
            Conversation.state.in_([st.value for st in FINAL_STATES]),
            func.coalesce(Conversation.last_inbound_at, Conversation.started_at) < cut))
        traces = await s.execute(delete(LlmTrace).where(LlmTrace.created_at < cut,
                                                        LlmTrace.conversation_id.in_(closed)))
        msgs = await s.execute(delete(Message).where(Message.created_at < cut, Message.conversation_id.in_(closed)))
        await s.execute(delete(ManagerNote).where(ManagerNote.created_at < cut))  # nobody took the note in all that time
        erased = await _erase_people(s, (now or utcnow()) - timedelta(days=personal)) if personal else 0
        await s.commit()
    return {"messages_deleted": msgs.rowcount or 0, "traces_deleted": traces.rowcount or 0,  # type: ignore[attr-defined]
            "people_erased": erased}


async def _erase_people(s: AsyncSession, cut: datetime) -> int:
    """Name, phone, company and chat number of the customers whose last message is older than `cut`."""
    last = (select(Conversation.contact_id, func.max(func.coalesce(Conversation.last_inbound_at, Conversation.started_at)).label("at"))
            .group_by(Conversation.contact_id).subquery())
    contacts = (await s.execute(select(Contact).join(last, last.c.contact_id == Contact.id).where(
        last.c.at < cut, Contact.external_chat_id.not_like("erased-%")))).scalars().all()
    for contact in contacts:
        contact.name = contact.phone = None
        contact.external_chat_id = f"erased-{contact.id}"  # the chat number leads to a person too; he may write again as a new customer
        for lead in (await s.execute(select(Lead).join(Conversation, Conversation.id == Lead.conversation_id).where(
                Conversation.contact_id == contact.id))).scalars().all():
            lead.fields = {k: v for k, v in (lead.fields or {}).items() if k not in PERSONAL_FIELDS}
    return len(contacts)
