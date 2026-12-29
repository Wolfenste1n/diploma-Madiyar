"""Worker process: takes jobs from the queue and runs periodic jobs."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import aliased

from leadagent.container import Container
from leadagent.core.service import answer_early, join_quick_messages
from leadagent.db.models import Contact, Conversation, Message
from leadagent.jobs.followup import run_followups
from leadagent.jobs.retention import run_retention
from leadagent.timeutil import utcnow

log = logging.getLogger(__name__)

MAX_JOB_ATTEMPTS = 3
QUEUE_RETRY_S = 2.0
# Stored messages without an answer are looked for this far back; older ones are the manager's business.
UNANSWERED_MAX_AGE = timedelta(hours=24)
UNANSWERED_MIN_AGE = timedelta(minutes=5)


class Worker:
    def __init__(self, c: Container, concurrency: int = 1) -> None:
        self.c = c
        self.concurrency = concurrency
        # The model starts during the pause for quick messages. Not on SQLite: while a turn is open there, no other
        # connection can store the next message, so the agent waits first.
        self.early_start = not c.settings.is_sqlite()
        self._stop = asyncio.Event()
        self.processed = 0
        self.failed = 0
        self._requeued: set[uuid.UUID] = set()

    def stop(self) -> None:
        self._stop.set()

    async def process(self, job: dict[str, Any]) -> None:
        if job.get("kind") != "inbound":
            log.warning("unknown job kind: %s", job.get("kind"))
            return
        key = job.get("conversation_id") or job["message_id"]
        try:
            async with self.c.queue.lock(key):
                message_id, quiet_s = uuid.UUID(job["message_id"]), self.c.settings.join_messages_s
                if self.early_start and quiet_s > 0:
                    await answer_early(self.c.sessionmaker, message_id, quiet_s, self.c.engine.handle_message)
                else:
                    await self.c.engine.handle_message(await join_quick_messages(self.c.sessionmaker, message_id, quiet_s))
            self.processed += 1
        except Exception:
            attempts = int(job.get("attempts", 0)) + 1
            log.exception("job failed (attempt %d): %s", attempts, job)
            if attempts < MAX_JOB_ATTEMPTS:
                await asyncio.sleep(min(2 ** attempts, 10))
                await self.c.queue.put({**job, "attempts": attempts})
            else:
                self.failed += 1
                if await self.c.notifier.notify(await self._failure_note(uuid.UUID(job["message_id"]))):
                    await self._give_up(uuid.UUID(job["message_id"]))

    async def _give_up(self, message_id: uuid.UUID) -> None:
        """The manager has been told: the message is not tried again after every start. While the database is
        down the mark cannot be written, and then the message is found again later, as it should be."""
        with contextlib.suppress(Exception):
            async with self.c.sessionmaker() as s:
                msg = await s.get(Message, message_id)
                if msg is not None and msg.processed_at is None:
                    msg.processed_at = utcnow()
                    await s.commit()

    async def _failure_note(self, message_id: uuid.UUID) -> str:
        """What the manager needs to answer the customer himself."""
        try:
            async with self.c.sessionmaker() as s:
                row = (await s.execute(
                    select(Message.body, Contact.name, Contact.phone, Contact.channel, Contact.external_chat_id)
                    .join(Conversation, Message.conversation_id == Conversation.id)
                    .join(Contact, Conversation.contact_id == Contact.id).where(Message.id == message_id))).first()
        except Exception:
            row = None
        if row is None:
            return f"Бот не смог ответить клиенту (сообщение {message_id}). Проверьте логи воркера."
        who = ", ".join(str(p) for p in (row.name, row.phone, f"{row.channel} {row.external_chat_id}") if p)
        return f"Бот не смог ответить клиенту, ответьте сами.\nКлиент: {who}\nСообщение: {(row.body or '')[:300]}"

    async def requeue_unanswered(self, min_age: timedelta = UNANSWERED_MIN_AGE) -> int:
        """Put stored messages that nobody has processed back on the queue, each once per process.

        A message is stored before its job: if the queue was down at that moment, or all attempts failed
        during an outage, only the row without processed_at is left."""
        now = utcnow()
        later = aliased(Message)
        async with self.c.sessionmaker() as s:
            rows = (await s.execute(
                select(Message.id, Message.conversation_id,
                       # The customer has written again and got an answer: a late reply would confuse him.
                       select(later.id).where(later.conversation_id == Message.conversation_id, later.direction == "in",
                                              later.processed_at.is_not(None),
                                              later.created_at > Message.created_at).exists().label("outdated"))
                .where(Message.direction == "in", Message.processed_at.is_(None),
                       Message.created_at >= now - UNANSWERED_MAX_AGE, Message.created_at <= now - min_age)
                .order_by(Message.created_at).limit(100))).all()
        count = 0
        for message_id, conversation_id, outdated in rows:
            if message_id in self._requeued:
                continue
            if outdated:
                if await self.c.notifier.notify(await self._failure_note(message_id)):  # the manager answers it
                    await self._give_up(message_id)
                self._requeued.add(message_id)
                continue
            await self.c.queue.put({"kind": "inbound", "message_id": str(message_id),
                                    "conversation_id": str(conversation_id)})
            self._requeued.add(message_id)
            count += 1
        if count:
            log.warning("put %d unanswered messages back on the queue", count)
        return count

    async def _after_outage(self) -> None:
        try:
            await self.requeue_unanswered(min_age=timedelta(0))
        except Exception:
            log.exception("could not look for unanswered messages")

    async def _loop(self) -> None:
        was_away = False
        while not self._stop.is_set():
            try:
                got = await self.c.queue.get(timeout=2.0)
                if was_away:
                    # A message that came meanwhile is stored, but its job is not: do not wait five minutes for it.
                    # A job that is on the queue as well does no harm, an answered message is skipped.
                    was_away = False
                    await self._after_outage()
                if got is None:
                    continue
                job, token = got
                # Acknowledged only after the work is done. When the worker is stopped in the middle of an
                # answer, the job stays in the processing list and recover() returns it at the next start.
                await self.process(job)
                await self.c.queue.ack(token)
            except Exception:
                log.exception("the queue is not available, trying again in %.0f s", QUEUE_RETRY_S)
                was_away = True
                await asyncio.sleep(QUEUE_RETRY_S)

    async def _periodic(self) -> None:
        ticks = 0
        while not self._stop.is_set():
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(self._stop.wait(), timeout=60)
            if self._stop.is_set():
                return
            ticks += 1
            try:
                await self.requeue_unanswered()
                await self.c.crm_sync.retry_failed()
                await self.c.crm_sync.retry_notes()
                sent = await self.c.notifier.flush_deferred() + await self.c.notifier.send_waiting()
                if sent:
                    log.info("sent %d notes that waited for the working hours", sent)
                if ticks % 10 == 0:
                    stats = await run_followups(self.c)
                    if any(stats.values()):
                        log.info("follow-ups: %s", stats)
                # Soon after every start and then daily: this server is often switched off before a day passes.
                if ticks % (60 * 24) == 5:
                    log.info("retention: %s", await run_retention(self.c))
            except Exception:
                log.exception("periodic job failed")

    async def run(self) -> None:
        recovered = await self.c.queue.recover()
        if recovered:
            log.info("put %d unfinished jobs back on the queue", recovered)
        try:
            await self.requeue_unanswered(min_age=timedelta(0))
        except Exception:
            log.exception("could not look for unanswered messages")
        try:
            pending = await self.c.crm_sync.retry_pending()
            if pending:
                log.info("sent %d leads that had not reached the CRM", pending)
        except Exception:
            log.exception("could not resend pending CRM leads")
        warm = getattr(self.c.llm, "warm_up", None)
        if warm is not None:
            try:
                await warm()
            except Exception:
                log.warning("could not load the model in advance; it is loaded on the first message")
        tasks = [asyncio.create_task(self._loop()) for _ in range(self.concurrency)]
        tasks.append(asyncio.create_task(self._periodic()))
        log.info("worker started (concurrency=%d)", self.concurrency)
        try:
            await self._stop.wait()
        finally:
            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
