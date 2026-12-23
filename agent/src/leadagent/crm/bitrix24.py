"""Bitrix24 adapter through an inbound webhook (REST API, scope "crm" and "im").

Idempotency: every lead gets ORIGINATOR_ID (this system) and ORIGIN_ID (the
conversation key). Before creating a lead the adapter looks it up by these two
fields, so a repeated run updates the same lead instead of adding a duplicate.

The crm.lead.* methods are used because they work on every Bitrix24 plan; the
newer crm.item.* family can replace them later without changing callers.

Portals in the Simple CRM mode (no leads) turn every new lead into a deal and a
contact at once, and the manager sees only the deal. For such portals the adapter
works with deals and contacts directly (entity "deal"; "auto" asks the portal
which mode it uses).
"""

from __future__ import annotations

import asyncio
import hashlib
import html
import logging
from typing import Any

import httpx

from leadagent.crm.base import CRMError, CRMTakenByManager, LeadCard

log = logging.getLogger(__name__)

RETRYABLE_ERRORS = {"QUERY_LIMIT_EXCEEDED", "INTERNAL_SERVER_ERROR", "OPERATION_TIME_LIMIT"}


# Standard lead statuses of a new portal. Own stages ("Бот: собирает данные", "Нужен менеджер")
# can be created in CRM settings and mapped with BITRIX24_STATUS_MAP.
DEFAULT_STATUS_MAP = {
    "New": "NEW",
    "Collecting": "IN_PROCESS",
    "Confirming": "IN_PROCESS",
    "Silent": "IN_PROCESS",
    "Handoff": "IN_PROCESS",
    "Done": "PROCESSED",
}


# Stages of the default deal pipeline. The agent keeps a new deal in NEW while it collects
# the data and moves it to PREPARATION ("Подготовка документов": the offer can be prepared)
# when the customer has confirmed the card.
DEFAULT_DEAL_STAGE_MAP = {
    "New": "NEW",
    "Collecting": "NEW",
    "Confirming": "NEW",
    "Silent": "NEW",
    "Handoff": "NEW",
    "Done": "PREPARATION",
}


class Bitrix24CRM:
    name = "bitrix24"

    def __init__(self, webhook_url: str, *, originator_id: str = "leadagent", manager_user_id: int | None = None,
                 source_id: str | None = None, custom_fields: dict[str, str] | None = None,
                 status_map: dict[str, str] | None = None, entity: str = "lead",
                 deal_stage_map: dict[str, str] | None = None,
                 http: httpx.AsyncClient | None = None, max_retries: int = 3, backoff_s: float = 1.0) -> None:
        if not webhook_url:
            raise ValueError("BITRIX24_WEBHOOK_URL is not set")
        self.base = webhook_url.rstrip("/")
        self.originator_id = originator_id
        self.manager_user_id = manager_user_id
        self.source_id = source_id
        self.custom_fields = custom_fields or {}
        # dialogue state -> Bitrix24 lead STATUS_ID; empty = statuses are not touched
        self.status_map = dict(DEFAULT_STATUS_MAP if status_map is None else status_map)
        if entity not in ("lead", "deal", "auto"):
            raise ValueError("BITRIX24_ENTITY must be lead, deal or auto")
        self.entity = entity
        self.deal_stage_map = dict(DEFAULT_DEAL_STAGE_MAP if deal_stage_map is None else deal_stage_map)
        self.max_retries = max_retries
        self.backoff_s = backoff_s
        self._http = http or httpx.AsyncClient(timeout=20)

    # ------------------------------------------------------------------ transport
    async def call(self, method: str, params: dict[str, Any]) -> Any:
        last_error = ""
        for attempt in range(self.max_retries + 1):
            try:
                resp = await self._http.post(f"{self.base}/{method}", json=params)
            except httpx.HTTPError as exc:
                last_error = f"{method}: {exc.__class__.__name__}"
            else:
                try:
                    data = resp.json()
                except ValueError:
                    data = {}
                if resp.status_code == 200 and "error" not in data:
                    return data.get("result")
                code = str(data.get("error") or resp.status_code)
                last_error = f"{method}: {code} {data.get('error_description', '')}".strip()
                if code not in RETRYABLE_ERRORS and resp.status_code < 500 and resp.status_code != 429:
                    raise CRMError(last_error, retryable=False)
            if attempt < self.max_retries:
                await asyncio.sleep(self.backoff_s * (2 ** attempt))
        raise CRMError(last_error, retryable=True)

    # ------------------------------------------------------------------ mapping
    def _comments(self, card: LeadCard) -> str:
        lines = [f"<b>Класс лида:</b> {card.qualification}"]
        if card.summary:
            lines.append(f"<b>Кратко:</b> {html.escape(card.summary)}")
        if card.missing:
            lines.append(f"<b>Не хватает:</b> {html.escape(', '.join(card.missing))}")
        if card.chat_link:
            lines.append(f"<b>Чат:</b> {html.escape(card.chat_link)}")
        if card.transcript:
            lines.append("<b>Переписка:</b><br>" + html.escape(card.transcript).replace("\n", "<br>"))
        return "<br>".join(lines)

    def _fields(self, card: LeadCard, *, include_phone: bool) -> dict[str, Any]:
        fields: dict[str, Any] = {
            "TITLE": card.title,
            "COMMENTS": self._comments(card),
            "SOURCE_DESCRIPTION": f"LeadAgent: {card.source}",
            "ORIGINATOR_ID": self.originator_id,
            "ORIGIN_ID": card.key,
        }
        if card.name:
            fields["NAME"] = card.name
        if card.fields.get("company"):
            fields["COMPANY_TITLE"] = card.fields["company"]
        if card.city:
            fields["ADDRESS_CITY"] = card.city
        if self.source_id:
            fields["SOURCE_ID"] = self.source_id
        if self.manager_user_id:
            fields["ASSIGNED_BY_ID"] = self.manager_user_id
        if include_phone and card.phone:
            fields["PHONE"] = [{"VALUE": card.phone, "VALUE_TYPE": "WORK"}]
        mapping = {"qualification": card.qualification, **{k: v for k, v in card.fields.items() if v}}
        for key, uf_name in self.custom_fields.items():
            if key in mapping:
                fields[uf_name] = mapping[key]
        return fields

    # ------------------------------------------------------------------ operations
    async def find_lead(self, key: str) -> str | None:
        result = await self.call("crm.lead.list", {
            "filter": {"ORIGINATOR_ID": self.originator_id, "ORIGIN_ID": key},
            "select": ["ID"],
        })
        if result:
            return str(result[0]["ID"])
        return None

    async def _has_phone(self, lead_id: str, phone: str) -> bool:
        lead = await self.call("crm.lead.get", {"id": lead_id}) or {}
        return self._has_phone_in(lead, phone)

    @staticmethod
    def _has_phone_in(lead: dict[str, Any], phone: str) -> bool:
        digits = "".join(ch for ch in phone if ch.isdigit())[-10:]
        for item in lead.get("PHONE") or []:
            if "".join(ch for ch in str(item.get("VALUE", "")) if ch.isdigit()).endswith(digits):
                return True
        return False

    @staticmethod
    def _replace_phone(lead: dict[str, Any], phone: str) -> list[dict[str, Any]]:
        """The customer corrected the number: the phone the agent wrote earlier is overwritten.

        Bitrix24 appends a multifield value sent without ID, so the existing item is sent back
        with its ID and the new value. A lead without a phone simply gets a new item.
        """
        items = [i for i in (lead.get("PHONE") or []) if i.get("ID")]
        if not items:
            return [{"VALUE": phone, "VALUE_TYPE": "WORK"}]
        first = items[0]
        return [{"ID": first["ID"], "VALUE": phone, "VALUE_TYPE": first.get("VALUE_TYPE") or "WORK"}]

    async def resolve_entity(self) -> str:
        """lead or deal. With "auto" the portal is asked once: crm.settings.mode.get returns 1 for the
        Classic mode (leads and deals) and 2 for the Simple mode (deals only)."""
        if self.entity == "auto":
            mode = await self.call("crm.settings.mode.get", {})
            self.entity = "deal" if str(mode) == "2" else "lead"
            log.info("bitrix24 CRM mode %s: working with %ss", mode, self.entity)
        return self.entity

    async def upsert_lead(self, card: LeadCard, crm_lead_id: str | None = None) -> str:
        if await self.resolve_entity() == "deal":
            return await self.upsert_deal(card, crm_lead_id)
        lead_id = crm_lead_id or await self.find_lead(card.key)
        status = self.status_map.get(card.stage) if card.stage else None
        if lead_id is None:
            fields = self._fields(card, include_phone=True)
            if status:
                fields["STATUS_ID"] = status
            result = await self.call("crm.lead.add", {"fields": fields, "params": {"REGISTER_SONET_EVENT": "Y"}})
            log.info("bitrix24 lead %s created for %s", result, card.key)
            await self._remember(card, "crm.lead.get", str(result))
            return str(result)
        current = await self.call("crm.lead.get", {"id": lead_id}) or {}
        self._check_not_taken(card, current, lead_id)
        include_phone = bool(card.phone) and not self._has_phone_in(current, card.phone or "")
        fields = self._fields(card, include_phone=include_phone)
        if include_phone and fields.get("PHONE"):
            fields["PHONE"] = self._replace_phone(current, card.phone or "")
        # The status is changed only while the lead is still in one of "our" statuses: once a manager
        # has moved it further in the funnel (e.g. CONVERTED), the agent no longer touches it.
        if status and str(current.get("STATUS_ID") or "NEW") in self.managed_statuses:
            fields["STATUS_ID"] = status
        await self.call("crm.lead.update", {"id": lead_id, "fields": fields})
        log.info("bitrix24 lead %s updated for %s", lead_id, card.key)
        await self._remember(card, "crm.lead.get", lead_id)
        return lead_id

    @property
    def managed_statuses(self) -> set[str]:
        return {"NEW", *self.status_map.values()}

    # ------------------------------------------------------------------ who works with the card
    @staticmethod
    def _fingerprint(current: dict[str, Any]) -> str:
        parts = [str(current.get(k) or "") for k in
                 ("TITLE", "STATUS_ID", "STAGE_ID", "ASSIGNED_BY_ID", "OPPORTUNITY", "COMMENTS")]
        return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()

    def _check_not_taken(self, card: LeadCard, current: dict[str, Any], crm_id: str) -> None:
        """The agent fills the card only until a person starts to work with it."""
        if card.track and card.fingerprint and self._fingerprint(current) != card.fingerprint:
            raise CRMTakenByManager(crm_id)

    async def _remember(self, card: LeadCard, method: str, crm_id: str) -> None:
        """Read the card back: Bitrix24 may store the text in a slightly different form."""
        if card.track:
            try:
                card.fingerprint = self._fingerprint(await self.call(method, {"id": crm_id}) or {})
            except CRMError as exc:
                card.fingerprint = None
                log.warning("could not read %s %s back: %s", method, crm_id, exc)

    # ------------------------------------------------------------------ deals (Simple CRM mode)
    async def find_deal(self, key: str) -> str | None:
        result = await self.call("crm.deal.list", {
            "filter": {"ORIGINATOR_ID": self.originator_id, "ORIGIN_ID": key},
            "select": ["ID"],
        })
        return str(result[0]["ID"]) if result else None

    async def _find_contact_by_phone(self, phone: str) -> str | None:
        found = await self.call("crm.duplicate.findbycomm", {
            "type": "PHONE", "values": [phone], "entity_type": "CONTACT",
        })
        # Bitrix24 returns an empty list when nothing is found and a dict by entity type otherwise.
        ids = (found.get("CONTACT") or []) if isinstance(found, dict) else []
        return str(ids[0]) if ids else None

    async def _upsert_contact(self, card: LeadCard, contact_id: str | None) -> str | None:
        """The contact of the deal: found by phone, created when the name or the phone is known,
        and updated when the customer corrects them."""
        if not contact_id and not card.phone and not card.name:
            return None
        if not contact_id and card.phone:
            contact_id = await self._find_contact_by_phone(card.phone)
        fields: dict[str, Any] = {}
        if card.name:
            fields["NAME"] = card.name
        if contact_id is None:
            fields.setdefault("NAME", f"Клиент из {card.source or 'мессенджера'}")
            if card.phone:
                fields["PHONE"] = [{"VALUE": card.phone, "VALUE_TYPE": "WORK"}]
            if self.manager_user_id:
                fields["ASSIGNED_BY_ID"] = self.manager_user_id
            if self.source_id:
                fields["SOURCE_ID"] = self.source_id
            fields["ORIGINATOR_ID"] = self.originator_id
            fields["ORIGIN_ID"] = card.key
            result = await self.call("crm.contact.add", {"fields": fields})
            return str(result)
        if card.phone:
            current = await self.call("crm.contact.get", {"id": contact_id}) or {}
            if not self._has_phone_in(current, card.phone):
                fields["PHONE"] = self._replace_phone(current, card.phone)
        if fields:
            await self.call("crm.contact.update", {"id": contact_id, "fields": fields})
        return contact_id

    def _deal_fields(self, card: LeadCard) -> dict[str, Any]:
        comments = self._comments(card)
        if card.city:
            comments = f"<b>Город:</b> {html.escape(card.city)}<br>" + comments
        if card.fields.get("company"):
            comments = f"<b>Компания:</b> {html.escape(str(card.fields['company']))}<br>" + comments
        fields: dict[str, Any] = {
            "TITLE": card.title,
            "COMMENTS": comments,
            "SOURCE_DESCRIPTION": f"LeadAgent: {card.source}",
            "ORIGINATOR_ID": self.originator_id,
            "ORIGIN_ID": card.key,
        }
        if self.source_id:
            fields["SOURCE_ID"] = self.source_id
        if self.manager_user_id:
            fields["ASSIGNED_BY_ID"] = self.manager_user_id
        mapping = {"qualification": card.qualification, **{k: v for k, v in card.fields.items() if v}}
        for key, uf_name in self.custom_fields.items():
            if key in mapping:
                fields[uf_name] = mapping[key]
        return fields

    async def upsert_deal(self, card: LeadCard, crm_deal_id: str | None = None) -> str:
        deal_id = crm_deal_id or await self.find_deal(card.key)
        stage = self.deal_stage_map.get(card.stage) if card.stage else None
        fields = self._deal_fields(card)
        if deal_id is None:
            contact_id = await self._upsert_contact(card, None)
            if contact_id:
                fields["CONTACT_ID"] = contact_id
            if stage:
                fields["STAGE_ID"] = stage
            result = await self.call("crm.deal.add", {"fields": fields, "params": {"REGISTER_SONET_EVENT": "Y"}})
            log.info("bitrix24 deal %s created for %s", result, card.key)
            await self._remember(card, "crm.deal.get", str(result))
            return str(result)
        current = await self.call("crm.deal.get", {"id": deal_id}) or {}
        self._check_not_taken(card, current, deal_id)
        contact_id = await self._upsert_contact(card, str(current.get("CONTACT_ID") or "") or None)
        if contact_id and str(current.get("CONTACT_ID") or "") != contact_id:
            fields["CONTACT_ID"] = contact_id
        # Same rule as for leads: once the manager has moved the deal on, the agent leaves the stage alone.
        if stage and str(current.get("STAGE_ID") or "NEW") in {"NEW", *self.deal_stage_map.values()}:
            fields["STAGE_ID"] = stage
        await self.call("crm.deal.update", {"id": deal_id, "fields": fields})
        log.info("bitrix24 deal %s updated for %s", deal_id, card.key)
        await self._remember(card, "crm.deal.get", deal_id)
        return deal_id

    async def notify_manager(self, text: str, crm_lead_id: str | None = None) -> None:
        if not self.manager_user_id:
            return
        message = text
        if crm_lead_id:
            if self.entity == "deal":
                message += f"\n[url=/crm/deal/details/{crm_lead_id}/]Открыть сделку {crm_lead_id}[/url]"
            else:
                message += f"\n[url=/crm/lead/details/{crm_lead_id}/]Открыть лид {crm_lead_id}[/url]"
        await self.call("im.notify.personal.add", {"USER_ID": self.manager_user_id, "MESSAGE": message})

    async def health(self) -> dict[str, Any]:
        try:
            await self.call("crm.lead.fields", {})
        except CRMError as exc:
            return {"status": "down", "adapter": "bitrix24", "error": str(exc)[:200]}
        return {"status": "ok", "adapter": "bitrix24"}

    async def close(self) -> None:
        await self._http.aclose()
