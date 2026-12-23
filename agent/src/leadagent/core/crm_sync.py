"""Writes lead cards to the CRM with retries and keeps the result in crm_sync."""

from __future__ import annotations

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from leadagent.core.cards import lead_card, manager_note
from leadagent.core.notify import ManagerNotifier
from leadagent.core.rules import Rules
from leadagent.crm.base import CRMAdapter, CRMError, CRMTakenByManager
from leadagent.db.models import Contact, Conversation, CrmSync, Lead, Message
from leadagent.timeutil import utcnow

log = logging.getLogger(__name__)


class CrmSyncService:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession], crm: CRMAdapter, notifier: ManagerNotifier,
                 rules: Rules, max_attempts: int = 3) -> None:
        self.sessionmaker = sessionmaker
        self.crm = crm
        self.notifier = notifier
        self.rules = rules
        self.max_attempts = max_attempts

    async def sync(self, lead_id: uuid.UUID, reason: str | None = None, notify: bool = True) -> CrmSync:
        """Create or update the CRM lead for this lead. Never raises on CRM errors."""
        async with self.sessionmaker() as s:
            lead = await s.get(Lead, lead_id)
            if lead is None:
                raise ValueError(f"lead {lead_id} not found")
            conv = await s.get(Conversation, lead.conversation_id)
            assert conv is not None
            contact = await s.get(Contact, conv.contact_id)
            assert contact is not None
            rows = (await s.execute(
                select(Message.direction, Message.body).where(Message.conversation_id == conv.id)
                .order_by(Message.created_at)
            )).all()
            sync = (await s.execute(select(CrmSync).where(CrmSync.lead_id == lead.id))).scalar_one_or_none()
            if sync is None:
                sync = CrmSync(lead_id=lead.id, crm=self.crm.name, status="pending", attempts=0)
                s.add(sync)
            # Once a person has answered the customer or changed the card in the CRM, the card is his.
            answered = (await s.execute(select(Message.id).where(
                Message.conversation_id == conv.id, Message.direction == "out",
                Message.kind.in_(("manager", "manager_app"))).limit(1))).first() is not None
            if answered and sync.crm_lead_id:
                sync.status = "manager"
            card = lead_card(
                key=f"{contact.channel}:{contact.external_chat_id}:{str(conv.id)[:8]}",
                channel=contact.channel, fields=dict(lead.fields), qualification=lead.qualification,
                missing=list(lead.missing_fields), rules=self.rules,
                messages=[(r.direction, r.body) for r in rows], stage=conv.state,
            )
            card.track, card.fingerprint = True, sync.fingerprint
            if sync.status == "manager":
                await s.commit()
                if notify:
                    await self.notifier.notify(manager_note(card, reason), sync.crm_lead_id,
                                               urgent=lead.qualification == "HOT" or reason == "complaint")
                return sync
            sync.attempts += 1
            try:
                crm_id = await self.crm.upsert_lead(card, sync.crm_lead_id)
            except CRMTakenByManager as exc:
                sync.crm_lead_id, sync.status = exc.crm_id, "manager"
                await s.commit()
                log.info("lead %s: card %s is the manager's now, the agent leaves it alone", lead.id, exc.crm_id)
                if notify:
                    await self.notifier.notify(manager_note(card, reason), exc.crm_id,
                                               urgent=lead.qualification == "HOT" or reason == "complaint")
                return sync
            except CRMError as exc:
                sync.status = "failed"
                sync.last_error = str(exc)[:1000]
                await s.commit()
                log.warning("CRM sync failed for lead %s (attempt %d): %s", lead.id, sync.attempts, exc)
                if sync.attempts >= self.max_attempts:
                    await self.notifier.notify(
                        f"Не удалось записать лид в CRM после {sync.attempts} попыток: {card.title}. "
                        f"Ошибка: {sync.last_error}")
                return sync
            sync.crm_lead_id = crm_id
            sync.status = "ok"
            sync.attempts = 0  # the limit is for one write, not for the whole dialogue
            sync.fingerprint = card.fingerprint
            sync.last_error = None
            sync.synced_at = utcnow()
            await s.commit()
        if notify:
            await self.notifier.notify(manager_note(card, reason), crm_id,
                                       urgent=lead.qualification == "HOT" or reason == "complaint")
        return sync

    async def retry_pending(self) -> int:
        """Send leads that were saved but never reached the CRM (the process stopped in between).

        Called once when the worker starts, before it takes new jobs.
        """
        async with self.sessionmaker() as s:
            ids = (await s.execute(select(CrmSync.lead_id).where(CrmSync.status == "pending"))).scalars().all()
        for lead_id in ids:
            await self.sync(lead_id)
        return len(ids)

    async def retry_failed(self) -> int:
        """Retry leads whose last sync failed and that still have attempts left."""
        async with self.sessionmaker() as s:
            ids = (await s.execute(
                select(CrmSync.lead_id).where(CrmSync.status == "failed", CrmSync.attempts < self.max_attempts)
            )).scalars().all()
        for lead_id in ids:
            await self.sync(lead_id)
        return len(ids)
