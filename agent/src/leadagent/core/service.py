"""Accepting incoming messages: deduplicate, store, enqueue.

Every channel adapter calls `accept_inbound`. The message is stored first (a
repeated delivery hits the unique key and is dropped), then a job is put on the
queue. The webhook or poller can answer the channel at once.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from leadagent.channels.base import InboundMessage
from leadagent.core import textutil
from leadagent.core.state_machine import FINAL_STATES, State
from leadagent.db.models import Contact, Conversation, Lead, Message
from leadagent.queue import JobQueue
from leadagent.timeutil import utcnow

log = logging.getLogger(__name__)

ADDITION_WINDOW = timedelta(hours=24)


async def _contact(s: AsyncSession, inbound: InboundMessage) -> Contact:
    contact = (await s.execute(
        select(Contact).where(Contact.channel == inbound.channel, Contact.external_chat_id == inbound.chat_id)
    )).scalar_one_or_none()
    if contact is None:
        contact = Contact(channel=inbound.channel, external_chat_id=inbound.chat_id, name=(inbound.name or "")[:120] or None,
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
        # Shortly after "Заявка принята" the message goes to the finished conversation; the engine decides
        # whether it is an addition ("Спасибо", "не 100, а 200 м2") or a new request.
        conv = (await s.execute(
            select(Conversation).where(Conversation.contact_id == contact.id)
            .order_by(Conversation.started_at.desc()).limit(1))).scalar_one_or_none()
        # A request the customer cancelled himself is Closed with auto_reply on (/new and /close switch it off).
        ended = conv is not None and (conv.state == State.DONE.value or (conv.state == State.CLOSED.value and conv.auto_reply))
        if conv is not None and (not ended or conv.closed_at is None
                                 or utcnow() - conv.closed_at > ADDITION_WINDOW):
            conv = None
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


def _looks_finished(text: str) -> bool:
    """"Нужен пеноплекс 50 мм, 20 листов" or a question is a whole message; "пеноплекс" is probably only its beginning."""
    return "?" in text or len(text.split()) >= 5 or textutil.find_phone(text) is not None


async def join_quick_messages(sessionmaker: async_sessionmaker[AsyncSession], message_id: uuid.UUID, quiet_s: float) -> uuid.UUID:
    """"Пеноплекс", "50", "20 листов" sent one after another are one message with one answer.

    Waits until the customer has been silent for `quiet_s` (three times as long at most, less than half of it after a
    message that looks finished: nobody should wait for the answer to a complete question), then puts the waiting texts
    into the last message; the earlier rows stay in the database with the kind "joined" and are not shown twice.
    Returns the message to process. Files are not joined: each one goes to the manager."""
    if quiet_s <= 0:
        return message_id
    for _ in range(4):
        async with sessionmaker() as s:
            msg = await s.get(Message, message_id)
            if msg is None or msg.processed_at is not None or msg.kind != "text":
                return message_id
            rows = list((await s.execute(select(Message).where(
                Message.conversation_id == msg.conversation_id, Message.direction == "in", Message.processed_at.is_(None),
                Message.created_at >= msg.created_at).order_by(Message.created_at, Message.id).limit(20))).scalars())
            burst: list[Message] = []
            for row in rows:
                if row.kind != "text":
                    break  # a file in between: what was written before it is answered first
                burst.append(row)
            silent = (utcnow() - burst[-1].created_at).total_seconds() if burst else quiet_s
            waited = (utcnow() - msg.created_at).total_seconds()
            pause = quiet_s * 0.4 if burst and _looks_finished(burst[-1].body or "") else quiet_s
            if silent >= pause or waited >= 3 * quiet_s:
                if len(burst) < 2:
                    return message_id
                last = burst[-1]
                last.body = "\n".join(m.body for m in burst if m.body)[:4000]
                for m in burst[:-1]:
                    m.kind, m.processed_at = "joined", utcnow()
                await s.commit()
                return last.id
        await asyncio.sleep(max(0.05, min(pause - silent, 3 * quiet_s - waited)))
    return message_id


async def redeliver_last(sessionmaker: async_sessionmaker[AsyncSession], queue: JobQueue,
                         channel: str, chat_id: str) -> dict[str, Any]:
    """Pass the last stored customer message of a chat through the intake again.

    The same happens when a channel delivers an update twice (Telegram after a restart before
    the offset was saved, WhatsApp on a webhook retry). The message must be ignored: no second
    reply and no second CRM lead. Returns counts before and after for the demonstration.
    """
    async def counts(s: AsyncSession) -> tuple[int, int]:
        msgs = (await s.execute(select(func.count()).select_from(Message))).scalar_one()
        leads = (await s.execute(select(func.count()).select_from(Lead))).scalar_one()
        return int(msgs), int(leads)

    async with sessionmaker() as s:
        last = (await s.execute(
            select(Message).join(Conversation, Message.conversation_id == Conversation.id)
            .join(Contact, Conversation.contact_id == Contact.id)
            .where(Contact.channel == channel, Contact.external_chat_id == chat_id,
                   Message.direction == "in", Message.channel_message_id.is_not(None))
            .order_by(Message.created_at.desc()).limit(1)
        )).scalar_one_or_none()
        if last is None or last.channel_message_id is None:
            return {"error": f"no customer messages in {channel} chat {chat_id}", "ignored": False}
        before = await counts(s)
        inbound = InboundMessage(channel=channel, chat_id=chat_id, message_id=last.channel_message_id,
                                 text=last.body)
    accepted = await accept_inbound(sessionmaker, queue, inbound)
    async with sessionmaker() as s:
        after = await counts(s)
    return {
        "redelivered_message_id": inbound.message_id, "text": inbound.text[:80],
        "ignored": accepted is None and before == after,
        "messages_before": before[0], "messages_after": after[0],
        "leads_before": before[1], "leads_after": after[1],
    }
