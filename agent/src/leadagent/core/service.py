"""Accepting incoming messages: deduplicate, store, enqueue.

Every channel adapter calls `accept_inbound`. The message is stored first (a
repeated delivery hits the unique key and is dropped), then a job is put on the
queue. The webhook or poller can answer the channel at once.
"""

from __future__ import annotations

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from leadagent.channels.base import InboundMessage
from leadagent.core import textutil
from leadagent.core.state_machine import FINAL_STATES
from leadagent.db.models import Contact, Conversation, Message
from leadagent.queue import JobQueue
from leadagent.timeutil import utcnow

log = logging.getLogger(__name__)


async def _contact(s: AsyncSession, inbound: InboundMessage) -> Contact:
    contact = (await s.execute(
        select(Contact).where(Contact.channel == inbound.channel, Contact.external_chat_id == inbound.chat_id)
    )).scalar_one_or_none()
    if contact is None:
        contact = Contact(channel=inbound.channel, external_chat_id=inbound.chat_id, name=inbound.name,
                          language="ru")
        s.add(contact)
        try:
            await s.flush()
        except IntegrityError:
            await s.rollback()
            contact = (await s.execute(
                select(Contact).where(Contact.channel == inbound.channel,
                                      Contact.external_chat_id == inbound.chat_id)
            )).scalar_one()
    if inbound.name and not contact.name:
        contact.name = inbound.name[:120]
    if inbound.phone and not contact.phone:
        contact.phone = textutil.normalize_phone(inbound.phone)
    return contact


async def _active_conversation(s: AsyncSession, contact: Contact) -> Conversation:
    conv = (await s.execute(
        select(Conversation).where(Conversation.contact_id == contact.id,
                                   Conversation.state.not_in([st.value for st in FINAL_STATES]))
        .order_by(Conversation.started_at.desc()).limit(1)
    )).scalar_one_or_none()
    if conv is None:
        conv = Conversation(contact_id=contact.id, state="New")
        s.add(conv)
        await s.flush()
    return conv


async def store_inbound(s: AsyncSession, inbound: InboundMessage) -> Message | None:
    """Store the message. Returns None if this message was already stored."""
    dup = (await s.execute(
        select(Message.id).where(Message.channel == inbound.channel,
                                 Message.channel_message_id == inbound.message_id)
    )).scalar_one_or_none()
    if dup is not None:
        return None
    contact = await _contact(s, inbound)
    conv = await _active_conversation(s, contact)
    msg = Message(conversation_id=conv.id, channel=inbound.channel, direction="in", kind=inbound.kind,
                  channel_message_id=inbound.message_id, body=(inbound.text or "")[:4000],
                  created_at=utcnow())
    s.add(msg)
    try:
        await s.flush()
    except IntegrityError:
        await s.rollback()
        return None
    return msg


async def accept_inbound(sessionmaker: async_sessionmaker[AsyncSession], queue: JobQueue,
                         inbound: InboundMessage) -> uuid.UUID | None:
    async with sessionmaker() as s:
        msg = await store_inbound(s, inbound)
        if msg is None:
            log.info("duplicate message %s/%s ignored", inbound.channel, inbound.message_id)
            return None
        await s.commit()
        message_id, conversation_id = msg.id, msg.conversation_id
    await queue.put({"kind": "inbound", "message_id": str(message_id), "conversation_id": str(conversation_id)})
    return message_id
