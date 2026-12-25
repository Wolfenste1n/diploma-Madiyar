"""One reminder for chats where the customer stopped answering, then closing them.

WhatsApp allows free-form messages only within 24 hours after the customer's
last message, so for WhatsApp the reminder goes out before that window closes.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from sqlalchemy import select

from leadagent.channels.base import OutboundMessage
from leadagent.channels.whatsapp import window_open
from leadagent.container import Container
from leadagent.core.cards import item_label
from leadagent.core.state_machine import Event, State, next_state
from leadagent.db.models import Contact, Conversation, Lead, Message
from leadagent.timeutil import utcnow

log = logging.getLogger(__name__)

WHATSAPP_REMINDER_HOURS = 22.0


async def run_followups(c: Container, now: datetime | None = None) -> dict[str, int]:
    now = now or utcnow()
    rules = c.rules
    stats = {"reminded": 0, "silent_without_message": 0, "closed": 0}
    to_sync = []
    async with c.sessionmaker() as s:
        rows = (await s.execute(
            select(Conversation, Contact).join(Contact, Contact.id == Conversation.contact_id)
            .where(Conversation.state.in_([State.COLLECTING.value, State.CONFIRMING.value]),
                   Conversation.auto_reply.is_(True),  # /stop: no reminders either
                   Conversation.followup_sent_at.is_(None), Conversation.last_inbound_at.is_not(None))
        )).all()
        for conv, contact in rows:
            hours = rules.silent_after_hours
            if contact.channel == "whatsapp":
                hours = min(hours, WHATSAPP_REMINDER_HOURS)
            if conv.last_inbound_at is None or now - conv.last_inbound_at < timedelta(hours=hours):
                continue
            lead = (await s.execute(select(Lead).where(Lead.conversation_id == conv.id))).scalar_one_or_none()
            template = (rules.followup_text_kk if contact.language == "kk" else "") or rules.followup_text
            text = template.format(item=item_label(dict(lead.fields) if lead else {}, rules))
            sender = c.senders.get(contact.channel)
            can_send = sender is not None and text and (
                contact.channel != "whatsapp" or window_open(conv.last_inbound_at, now))
            if can_send:
                assert sender is not None
                try:
                    await sender.send(OutboundMessage(chat_id=contact.external_chat_id, text=text))
                    s.add(Message(conversation_id=conv.id, channel=contact.channel, direction="out",
                                  kind="followup", body=text))
                    stats["reminded"] += 1
                except Exception as exc:
                    log.warning("follow-up failed for %s: %s", conv.id, exc)
                    continue
            else:
                stats["silent_without_message"] += 1
            conv.followup_sent_at = now
            conv.state = next_state(conv.state, Event.NO_REPLY)

        wait = timedelta(hours=max(rules.close_after_hours - rules.silent_after_hours, 1))
        silent = (await s.execute(
            select(Conversation).where(Conversation.state == State.SILENT.value,
                                       Conversation.followup_sent_at.is_not(None))
        )).scalars().all()
        for conv in silent:
            if conv.followup_sent_at is None or now - conv.followup_sent_at < wait:
                continue
            conv.state = next_state(conv.state, Event.FOLLOWUP_EXPIRED)
            conv.closed_at = now
            stats["closed"] += 1
            lead = (await s.execute(select(Lead).where(Lead.conversation_id == conv.id))).scalar_one_or_none()
            if lead is not None and lead.fields.get("product_category"):
                to_sync.append(lead.id)
        await s.commit()
    for lead_id in to_sync:
        await c.crm_sync.sync(lead_id, notify=False)
    return stats
