"""Notifications for the sales manager (Bitrix24 and, optionally, a Telegram chat)."""

from __future__ import annotations

import logging

from leadagent.channels.base import ChannelSender, OutboundMessage
from leadagent.crm.base import CRMAdapter

log = logging.getLogger(__name__)


class ManagerNotifier:
    def __init__(self, crm: CRMAdapter, telegram: ChannelSender | None = None,
                 manager_chat_id: str | None = None) -> None:
        self.crm = crm
        self.telegram = telegram
        self.manager_chat_id = manager_chat_id
        self.sent: list[str] = []

    async def notify(self, text: str, crm_lead_id: str | None = None) -> None:
        self.sent.append(text)
        try:
            await self.crm.notify_manager(text, crm_lead_id)
        except Exception as exc:
            log.warning("CRM notification failed: %s", exc)
        if self.telegram and self.manager_chat_id:
            try:
                await self.telegram.send(OutboundMessage(chat_id=self.manager_chat_id, text=text))
            except Exception as exc:
                log.warning("Telegram notification to manager failed: %s", exc)
