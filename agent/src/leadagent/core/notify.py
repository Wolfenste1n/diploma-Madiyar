"""Notifications for the sales manager (Bitrix24 and, optionally, a Telegram chat)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, time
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

    def is_open(self, now: datetime | None = None) -> bool:
        local = (now or datetime.now(ZoneInfo(self.tz))).astimezone(ZoneInfo(self.tz))
        return local.weekday() in self.days and self.start <= local.time() < self.end


@dataclass
class ManagerNotifier:
    crm: CRMAdapter
    telegram: ChannelSender | None = None
    manager_chat_id: str | None = None
    hours: WorkHours = field(default_factory=WorkHours)
    sent: list[str] = field(default_factory=list)
    deferred: list[str] = field(default_factory=list)

    async def notify(self, text: str, crm_lead_id: str | None = None, urgent: bool = True,
                     now: datetime | None = None) -> None:
        """Bitrix24 gets every note at once. The Telegram message about a lead that is not urgent waits
        for the working hours when the profile asks for it ("горячие сразу, остальные утром")."""
        self.sent.append(text)
        try:
            await self.crm.notify_manager(text, crm_lead_id)
        except Exception as exc:
            log.warning("CRM notification failed: %s", exc)
        if not urgent and self.hours.defer_outside and not self.hours.is_open(now):
            self.deferred.append(text)
            return
        await self._telegram(text)

    async def flush_deferred(self, now: datetime | None = None) -> int:
        """Send the notes that waited for the working hours, in one message. Called by the worker."""
        if not self.deferred or not self.hours.is_open(now):
            return 0
        notes, self.deferred = self.deferred, []
        await self._telegram("Заявки за нерабочее время:\n\n" + "\n\n".join(notes))
        return len(notes)

    async def _telegram(self, text: str) -> None:
        if self.telegram and self.manager_chat_id:
            try:
                await self.telegram.send(OutboundMessage(chat_id=self.manager_chat_id, text=text))
            except Exception as exc:
                log.warning("Telegram notification to manager failed: %s", exc)
