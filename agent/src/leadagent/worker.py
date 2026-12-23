"""Worker process: takes jobs from the queue and runs periodic jobs."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import uuid
from typing import Any

from leadagent.container import Container
from leadagent.jobs.followup import run_followups
from leadagent.jobs.retention import run_retention

log = logging.getLogger(__name__)

MAX_JOB_ATTEMPTS = 3


class Worker:
    def __init__(self, c: Container, concurrency: int = 1) -> None:
        self.c = c
        self.concurrency = concurrency
        self._stop = asyncio.Event()
        self.processed = 0
        self.failed = 0

    def stop(self) -> None:
        self._stop.set()

    async def process(self, job: dict[str, Any]) -> None:
        if job.get("kind") != "inbound":
            log.warning("unknown job kind: %s", job.get("kind"))
            return
        key = job.get("conversation_id") or job["message_id"]
        try:
            async with self.c.queue.lock(key):
                await self.c.engine.handle_message(uuid.UUID(job["message_id"]))
            self.processed += 1
        except Exception:
            attempts = int(job.get("attempts", 0)) + 1
            log.exception("job failed (attempt %d): %s", attempts, job)
            if attempts < MAX_JOB_ATTEMPTS:
                await asyncio.sleep(min(2 ** attempts, 10))
                await self.c.queue.put({**job, "attempts": attempts})
            else:
                self.failed += 1
                await self.c.notifier.notify(
                    f"Сообщение {job['message_id']} не обработано после {attempts} попыток. Проверьте логи воркера.")

    async def _loop(self) -> None:
        while not self._stop.is_set():
            got = await self.c.queue.get(timeout=2.0)
            if got is None:
                continue
            job, token = got
            try:
                await self.process(job)
            finally:
                await self.c.queue.ack(token)

    async def _periodic(self) -> None:
        ticks = 0
        while not self._stop.is_set():
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(self._stop.wait(), timeout=60)
            if self._stop.is_set():
                return
            ticks += 1
            try:
                await self.c.crm_sync.retry_failed()
                sent = await self.c.notifier.flush_deferred()
                if sent:
                    log.info("sent %d notes that waited for the working hours", sent)
                if ticks % 10 == 0:
                    stats = await run_followups(self.c)
                    if any(stats.values()):
                        log.info("follow-ups: %s", stats)
                if ticks % (60 * 24) == 0:
                    log.info("retention: %s", await run_retention(self.c))
            except Exception:
                log.exception("periodic job failed")

    async def run(self) -> None:
        recovered = await self.c.queue.recover()
        if recovered:
            log.info("put %d unfinished jobs back on the queue", recovered)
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
