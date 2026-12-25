"""Notifications for the sales manager (Bitrix24 and, optionally, a Telegram chat)."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from leadagent.channels.base import ChannelSender, OutboundMessage
from leadagent.crm.base import CRMAdapter

log = logging.getLogger(__name__)


@dataclass
class WorkHours:
    """When the manager wants Telegram messages about leads that are not urgent."""

    days: frozenset[int] = frozenset({0, 1, 2, 3, 4})   # Monday = 0
    start: time = time(9, 0)
    end: time = time(18, 0)
    tz: str = "Asia/Almaty"
    defer_outside: bool = False
    hot_call_min: int = 15   # the manager calls back on a hot request within so many minutes

    def is_open(self, now: datetime | None = None) -> bool:
        local = (now or datetime.now(ZoneInfo(self.tz))).astimezone(ZoneInfo(self.tz))
        return local.weekday() in self.days and self.start <= local.time() < self.end

    def next_call(self, urgent: bool, now: datetime | None = None) -> datetime:
        """When the manager should call back: a hot request within `hot_call_min` minutes, another one within two hours,
        both counted in working hours."""
        due = (now or datetime.now(ZoneInfo(self.tz))).astimezone(ZoneInfo(self.tz)) + timedelta(minutes=self.hot_call_min if urgent else 120)
        for _ in range(8):
            if self.days and (due.weekday() not in self.days or due.time() >= self.end):
                due = datetime.combine(due.date() + timedelta(days=1), self.start, tzinfo=due.tzinfo) + timedelta(minutes=15)
            elif due.time() < self.start:
                due = datetime.combine(due.date(), self.start, tzinfo=due.tzinfo) + timedelta(minutes=15)
            else:
                break
        return due.replace(second=0, microsecond=0)


@dataclass
class ManagerNotifier:
    crm: CRMAdapter
    telegram: ChannelSender | None = None
    manager_chat_id: str | None = None
    hours: WorkHours = field(default_factory=WorkHours)
    sent: list[str] = field(default_factory=list)
    deferred: list[str] = field(default_factory=list)
    sessionmaker: Any = None  # with a database the waiting notes survive a restart (table manager_note)

    async def notify(self, text: str, crm_lead_id: str | None = None, urgent: bool = True,
                     now: datetime | None = None) -> bool:
        """Bitrix24 gets every note at once. The Telegram message about a lead that is not urgent waits
        for the working hours when the profile asks for it ("горячие сразу, остальные утром").
        False if there are managers in Telegram and none of them got the message."""
        self.sent.append(text)
        try:
            await self.crm.notify_manager(text, crm_lead_id)
        except Exception as exc:
            log.warning("CRM notification failed: %s", exc)
        if not urgent and self.hours.defer_outside and not self.hours.is_open(now):
            if await self._keep(text, working_hours=True):
                return True
            self.deferred.append(text)
            return True
        return await self._telegram(text) or await self._keep(text)

    async def _keep(self, text: str, working_hours: bool = False) -> bool:
        if self.sessionmaker is None:
            return False
        from leadagent.db.models import ManagerNote
        try:
            async with self.sessionmaker() as s:
                s.add(ManagerNote(text=text, working_hours=working_hours))
                await s.commit()
            return True
        except Exception:
            log.exception("a note to the manager was not stored")
            return False

    async def send_waiting(self, now: datetime | None = None) -> int:
        """Send the stored notes to Telegram; the CRM has them already. Pauses of 1, 2, 4 ... 30 minutes."""
        if self.sessionmaker is None:
            return 0
        from sqlalchemy import select

        from leadagent.db.models import ManagerNote
        from leadagent.timeutil import utcnow
        sent = 0
        async with self.sessionmaker() as s:
            due = select(ManagerNote).where(ManagerNote.next_try_at <= utcnow())
            if not self.hours.is_open(now):
                due = due.where(ManagerNote.working_hours.is_(False))  # the rest must not take their places in the limit
            rows = (await s.execute(due.order_by(ManagerNote.created_at).limit(20))).scalars().all()
            for row in rows:
                if await self._telegram(row.text):
                    await s.delete(row)
                    sent += 1
                else:
                    row.attempts += 1
                    row.next_try_at = utcnow() + timedelta(minutes=min(2 ** (row.attempts - 1), 30))
                await s.commit()
        return sent

    async def flush_deferred(self, now: datetime | None = None) -> int:
        """Send the notes that waited for the working hours, in one message. Called by the worker."""
        if not self.deferred or not self.hours.is_open(now):
            return 0
        notes = list(self.deferred)
        if not await self._telegram("Заявки за нерабочее время:\n\n" + "\n\n".join(notes)):
            return 0  # nobody got it: try again later
        self.deferred = self.deferred[len(notes):]
        return len(notes)

    async def forward_file(self, channel: str, message_id: str | None) -> bool:
        """Copy the customer's file to every manager (Telegram). False if no manager got it."""
        forward = getattr(self.telegram, "copy_message", None)
        if channel != "telegram" or forward is None or not message_id or ":" not in message_id:
            return False
        from_chat, _, number = message_id.rpartition(":")
        delivered = False
        for chat_id in all_manager_ids(self.manager_chat_id):
            try:
                await forward(chat_id, from_chat, int(number))
                delivered = True
            except Exception as exc:
                log.warning("file was not forwarded to manager ***%s: %s", chat_id[-3:], exc)
        return delivered

    async def _telegram(self, text: str) -> bool:
        """Send to every manager; one who blocked the bot must not cost the others their note.
        False only if there are managers and none of them got the message."""
        ids = all_manager_ids(self.manager_chat_id)
        if not self.telegram or not ids:
            return True
        delivered = False
        for chat_id in ids:
            try:
                await self.telegram.send(OutboundMessage(chat_id=chat_id, text=text))
                delivered = True
            except Exception as exc:
                log.warning("Telegram notification to manager ***%s failed: %s", chat_id[-3:], exc)
        return delivered


def manager_ids(value: str | int | None) -> list[str]:
    """MANAGER_TELEGRAM_CHAT_ID may list several managers: "123,456"."""
    return [p.strip() for p in str(value or "").replace(";", ",").split(",") if p.strip()]


def all_manager_ids(value: str | int | None) -> list[str]:
    """Managers from the settings plus those who logged in with /login (shared data volume)."""
    ids = manager_ids(value)
    path = Path(os.environ.get("MANAGERS_FILE", "/app/data/telegram_managers.txt"))
    try:
        if path.is_file():
            ids += [i for i in manager_ids(path.read_text()) if i not in ids]
    except OSError:
        pass
    return ids
