"""Writes lead cards to the CRM with retries and keeps the result in crm_sync."""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections import defaultdict
from datetime import timedelta

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from leadagent.core.cards import lead_card, manager_note
from leadagent.core.notify import ManagerNotifier
from leadagent.core.rules import Rules
from leadagent.crm.base import CRMAdapter, CRMError, CRMTakenByManager, LeadCard
from leadagent.db.models import Contact, Conversation, CrmSync, Lead, Message
from leadagent.timeutil import utcnow

log = logging.getLogger(__name__)

MAX_RETRY_PAUSE_S = 3600
MAX_TOTAL_ATTEMPTS = 200  # about a week of hourly attempts


class CrmSyncService:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession], crm: CRMAdapter, notifier: ManagerNotifier,
                 rules: Rules, max_attempts: int = 3) -> None:
        self.sessionmaker = sessionmaker
        self.crm = crm
        self.notifier = notifier
        self.rules = rules
        self.max_attempts = max_attempts
        self._locks: defaultdict[uuid.UUID, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def sync(self, lead_id: uuid.UUID, reason: str | None = None, notify: bool = True) -> CrmSync:
        """Create or update the CRM lead for this lead. Never raises on CRM errors.

        The manager is told in Telegram even when the CRM is down: `note` stays in the database until sent."""
        async with self._locks[lead_id]:  # a retry and a new message must not create the card twice
            return await self._sync(lead_id, reason, notify)

    async def _tell(self, s: AsyncSession, sync: CrmSync, card: LeadCard, hot: bool, extra: str = "") -> None:
        if sync.note is None:
            return
        reason = None if sync.note == "done" else sync.note
        if not await self.notifier.notify(manager_note(card, reason) + extra, sync.crm_lead_id,
                                          urgent=hot or reason == "complaint"):
            return  # neither Telegram nor the database took it: retry_notes tries again
        sync.note = None
        await s.commit()

    async def _sync(self, lead_id: uuid.UUID, reason: str | None, notify: bool) -> CrmSync:
        async with self.sessionmaker() as s:
            lead = await s.get(Lead, lead_id)
            if lead is None:
                raise ValueError(f"lead {lead_id} not found")
            conv = await s.get(Conversation, lead.conversation_id)
            assert conv is not None
            contact = await s.get(Contact, conv.contact_id)
            assert contact is not None
            rows = (await s.execute(
                select(Message.direction, Message.body).where(Message.conversation_id == conv.id, Message.kind != "joined")
                .order_by(Message.created_at)
            )).all()
            sync = (await s.execute(select(CrmSync).where(CrmSync.lead_id == lead.id))).scalar_one_or_none()
            if sync is None:
                sync = CrmSync(lead_id=lead.id, crm=self.crm.name, status="pending", attempts=0)
                s.add(sync)
            if notify and sync.note is None:
                sync.note = reason or "done"
            hot = lead.qualification == "HOT"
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
                messages=[(r.direction, r.body) for r in rows], stage="Done" if conv.state == "Handoff" and conv.closed_at is not None else conv.state,  # accepted already
            )
            card.track, card.fingerprint = True, sync.fingerprint
            card.due = self.rules.work_hours.next_call(hot)
            if sync.status == "manager":
                await s.commit()
                await self._tell(s, sync, card, hot)
                return sync
            portal = str(getattr(self.crm, "portal_id", self.crm.name))
            if ":" in sync.crm and sync.crm != portal:
                self._forget_card(sync, card)  # another portal (a new demo account): the old number means nothing there
            sync.attempts += 1
            card.retry = sync.attempts > 1
            try:
                try:
                    crm_id = await self.crm.upsert_lead(card, sync.crm_lead_id)
                except CRMTakenByManager as exc:
                    if not exc.missing or ":" in sync.crm:
                        raise
                    self._forget_card(sync, card)  # written before portals were told apart: create it here
                    crm_id = await self.crm.upsert_lead(card, None)
            except CRMTakenByManager as exc:
                sync.crm_lead_id, sync.status = exc.crm_id, "manager"
                await s.commit()
                log.info("lead %s: card %s is the manager's now, the agent leaves it alone", lead.id, exc.crm_id)
                await self._tell(s, sync, card, hot)
                return sync
            except Exception as exc:  # also a broken answer of the portal: the manager must hear of the lead
                if not isinstance(exc, CRMError):
                    log.exception("unexpected CRM error for lead %s", lead.id)
                sync.fingerprint = card.fingerprint  # None if the update was sent but not confirmed
                sync.status = "failed"
                sync.last_error = str(exc)[:1000]
                sync.next_try_at = utcnow() + timedelta(seconds=min(60 * 2 ** (sync.attempts - 1), MAX_RETRY_PAUSE_S))
                await s.commit()
                log.warning("CRM sync failed for lead %s (attempt %d): %s", lead.id, sync.attempts, exc)
                if sync.attempts == self.max_attempts and sync.note is None:
                    sync.note = "crm_down"
                if sync.note is not None:
                    sync.attempts = max(sync.attempts, self.max_attempts)  # told now: no second note about this outage
                await self._tell(s, sync, card, hot, extra="\n\nВ CRM пока не записано, попробую ещё раз сам.")
                return sync
            sync.crm_lead_id = crm_id
            sync.crm = portal
            sync.status = "ok"
            sync.attempts = 0  # the limit is for one write, not for the whole dialogue
            sync.fingerprint = card.fingerprint
            sync.last_error = None
            sync.next_try_at = None
            sync.synced_at = utcnow()
            await s.commit()
            await self._tell(s, sync, card, hot)
        return sync

    @staticmethod
    def _forget_card(sync: CrmSync, card: LeadCard) -> None:
        sync.crm_lead_id = sync.fingerprint = card.fingerprint = None

    async def retry_notes(self) -> int:
        """Send the notes that no manager has received yet."""
        async with self.sessionmaker() as s:
            ids = (await s.execute(select(CrmSync.lead_id).where(
                CrmSync.note.is_not(None), CrmSync.status.in_(("ok", "manager"))))).scalars().all()
        for lead_id in ids:
            await self.sync(lead_id, notify=False)
        return len(ids)

    async def retry_pending(self) -> int:
        """Send leads that were saved but never reached the CRM (the process stopped in between).

        Called once when the worker starts, before it takes new jobs.
        """
        async with self.sessionmaker() as s:
            ids = (await s.execute(select(CrmSync.lead_id).where(CrmSync.status == "pending"))).scalars().all()
        for lead_id in ids:
            await self.sync(lead_id, notify=False)  # a note that was not sent is in the row itself
        return len(ids)

    async def retry_failed(self) -> int:
        """Try the CRM again after a growing pause (1, 2, 4 ... 60 minutes) until it answers."""
        now = utcnow()
        async with self.sessionmaker() as s:
            ids = (await s.execute(
                select(CrmSync.lead_id).where(CrmSync.status == "failed", CrmSync.attempts < MAX_TOTAL_ATTEMPTS,
                                              or_(CrmSync.next_try_at.is_(None), CrmSync.next_try_at <= now))
            )).scalars().all()
        for lead_id in ids:
            await self.sync(lead_id, notify=False)
        return len(ids)
