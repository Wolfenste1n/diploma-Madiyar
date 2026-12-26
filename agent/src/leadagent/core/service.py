"""Accepting incoming messages: deduplicate, store, enqueue.

Every channel adapter calls `accept_inbound`. The message is stored first (a
repeated delivery hits the unique key and is dropped), then a job is put on the
queue. The webhook or poller can answer the channel at once.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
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
MAX_BODY = 4000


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
                  channel_message_id=inbound.message_id, body=(inbound.text or "")[:MAX_BODY],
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


async def _burst(s: AsyncSession, msg: Message) -> list[Message]:
    """The message and the texts written after it that still have no answer."""
    rows = (await s.execute(select(Message).where(
        Message.conversation_id == msg.conversation_id, Message.direction == "in", Message.processed_at.is_(None),
        Message.created_at >= msg.created_at).order_by(Message.created_at, Message.id).limit(20))).scalars()
    burst: list[Message] = []
    size = 0
    for row in rows:
        size += len(row.body or "") + 1
        if row.kind != "text" or (burst and size > MAX_BODY):
            break  # a file in between or a very long text: what was written before it is answered first
        burst.append(row)
    return burst


def _pause_left(last: Message, first_at: datetime, quiet_s: float, finished: bool | None = None) -> float:
    """How long to wait for further messages: until the customer has been silent for `quiet_s` (three times as long at
    most, less than half of it after a message that looks finished: nobody should wait for the answer to a complete
    question)."""
    now = utcnow()
    pause = quiet_s * 0.4 if (_looks_finished(last.body or "") if finished is None else finished) else quiet_s
    return min(pause - (now - last.created_at).total_seconds(), 3 * quiet_s - (now - first_at).total_seconds())


async def _join(s: AsyncSession, burst: list[Message]) -> uuid.UUID:
    """Put the waiting texts into the last message; the earlier rows stay in the database with the kind "joined" and
    are not shown twice."""
    last = burst[-1]
    if len(burst) > 1:
        last.body = "\n".join(m.body for m in burst if m.body)[:MAX_BODY]
        for m in burst[:-1]:
            m.kind, m.processed_at = "joined", utcnow()
        await s.commit()
    return last.id


async def join_quick_messages(sessionmaker: async_sessionmaker[AsyncSession], message_id: uuid.UUID, quiet_s: float) -> uuid.UUID:
    """"Пеноплекс", "50", "20 листов" sent one after another are one message with one answer.

    Waits for the end of the pause, then joins the texts. Returns the message to process. Files are not joined: each
    one goes to the manager."""
    if quiet_s <= 0:
        return message_id
    for _ in range(4):
        async with sessionmaker() as s:
            msg = await s.get(Message, message_id)
            if msg is None or msg.processed_at is not None or msg.kind != "text":
                return message_id
            burst = await _burst(s, msg)
            left = _pause_left(burst[-1], msg.created_at, quiet_s) if burst else 0
            if left <= 0:
                return await _join(s, burst) if burst else message_id
        await asyncio.sleep(max(0.05, left))
    return message_id


class CustomerStillWriting(Exception):
    """Another message has come before the pause was over: the turn starts again with both texts."""


class Pause:
    """The pause for quick messages while the model already works (JOIN_MESSAGES_S).

    The engine asks `over()` before the first reply or note leaves the agent, and runs the model inside `during()`:
    a new message stops the model at once."""

    POLL_S = 0.2

    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession], message_id: uuid.UUID, first_at: datetime, quiet_s: float,
                 finished: bool | None = None) -> None:
        self.sessionmaker, self.message_id, self.first_at, self.quiet_s = sessionmaker, message_id, first_at, quiet_s
        self.finished = finished  # by the last text alone: the joined one has more words and may hold an earlier "?"
        self._over = False

    async def over(self) -> None:
        while not self._over:
            async with self.sessionmaker() as s:
                msg = await s.get(Message, self.message_id)
                burst = await _burst(s, msg) if msg is not None and msg.kind == "text" else []
            if len(burst) > 1:
                raise CustomerStillWriting
            left = _pause_left(burst[0], self.first_at, self.quiet_s, self.finished) if burst else 0
            if left <= 0:
                self._over = True
            else:
                await asyncio.sleep(max(0.02, min(left, self.POLL_S)))

    async def during(self, work: Awaitable[Any]) -> Any:
        task = asyncio.ensure_future(work)
        try:
            await self.over()
            return await task
        finally:
            if not task.done():
                task.cancel()
                await asyncio.wait({task})  # its own error must not hide the pause, a stop of the worker must get through
            if not task.cancelled():
                task.exception()


async def answer_early(sessionmaker: async_sessionmaker[AsyncSession], message_id: uuid.UUID, quiet_s: float,
                       handle: Callable[[uuid.UUID, Pause | None], Awaitable[Any]]) -> None:
    """Handle the message without waiting first: the pause runs while the model works, so it costs time only when it is
    longer than the model. Every further message stops the turn, the texts are joined and the turn starts again."""
    first_at: datetime | None = None
    while True:
        async with sessionmaker() as s:
            msg = await s.get(Message, message_id)
            if quiet_s <= 0 or msg is None or msg.processed_at is not None or msg.kind != "text":
                pause = None
            else:
                first_at = first_at or msg.created_at
                burst = await _burst(s, msg) or [msg]
                finished = _looks_finished(burst[-1].body or "")
                message_id = await _join(s, burst)
                pause = Pause(sessionmaker, message_id, first_at, quiet_s, finished)
        try:
            await handle(message_id, pause)
            return
        except CustomerStillWriting:
            log.info("the customer is still writing, the turn starts again")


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
