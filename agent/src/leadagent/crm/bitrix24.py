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
import re
from typing import Any

import httpx

from leadagent.crm.base import CRMAnswerLost, CRMError, CRMTakenByManager, LeadCard
from leadagent.crm.bitrix24_setup import FIELDS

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
# when the customer has confirmed the card or a person must answer him.
DEFAULT_DEAL_STAGE_MAP = {
    "New": "NEW",
    "Collecting": "NEW",
    "Confirming": "NEW",
    "Silent": "NEW",
    "Handoff": "PREPARATION",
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
        # Tells one portal from another without keeping the address or the secret of the webhook.
        host = self.base.split("//")[-1].split("/")[0].lower()
        self.portal_id = f"{self.name}:{hashlib.sha256(host.encode()).hexdigest()[:8]}"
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
        self.own_fields: set[str] | None = None  # which of bitrix24_setup.FIELDS the portal has
        self.max_retries = max_retries
        self.backoff_s = backoff_s
        self._http = http or httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0))

    # ------------------------------------------------------------------ transport
    async def call(self, method: str, params: dict[str, Any]) -> Any:
        last_error = ""
        for attempt in range(self.max_retries + 1):
            try:
                resp = await self._http.post(f"{self.base}/{method}", json=params)
            except httpx.HTTPError as exc:
                last_error = f"{method}: {exc.__class__.__name__}"
                if method.endswith(".add") and not isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout)):
                    # The card may have been created although the answer was lost: _add looks for it first.
                    raise CRMAnswerLost(last_error) from exc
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

    async def _add(self, method: str, params: dict[str, Any], key: str) -> str:
        """Create a card once: after a lost answer it is searched by our key before another attempt."""
        list_method = method.replace(".add", ".list")
        for attempt in range(self.max_retries + 1):
            try:
                return str(await self.call(method, params))
            except CRMAnswerLost:
                await asyncio.sleep(self.backoff_s * (2 ** attempt))
                found = await self.call(list_method, {
                    "filter": {"ORIGINATOR_ID": self.originator_id, "ORIGIN_ID": key}, "select": ["ID"]})
                if found:
                    return str(found[0]["ID"])
        raise CRMError(f"{method}: no answer", retryable=True)

    async def _get(self, method: str, crm_id: str) -> dict[str, Any]:
        """Read a card. One that a person has deleted is the manager's decision, not an error."""
        try:
            return await self.call(method, {"id": crm_id}) or {}
        except CRMError as exc:
            if not exc.retryable and "not found" in str(exc).lower():
                raise CRMTakenByManager(crm_id, missing=True) from exc
            raise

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
            result = await self._add("crm.lead.add", {"fields": fields, "params": {"REGISTER_SONET_EVENT": "Y"}}, card.key)
            log.info("bitrix24 lead %s created for %s", result, card.key)
            await self._remember(card, "crm.lead.get", str(result))
            return str(result)
        current = await self._get("crm.lead.get", lead_id)
        self._check_not_taken(card, current, lead_id)
        include_phone = bool(card.phone) and not self._has_phone_in(current, card.phone or "")
        fields = self._fields(card, include_phone=include_phone)
        if include_phone and fields.get("PHONE"):
            fields["PHONE"] = self._replace_phone(current, card.phone or "")
        # The status is changed only while the lead is still in one of "our" statuses: once a manager
        # has moved it further in the funnel (e.g. CONVERTED), the agent no longer touches it.
        if status and str(current.get("STATUS_ID") or "NEW") in self.managed_statuses:
            fields["STATUS_ID"] = status
        if card.track:
            card.fingerprint = f"?{self._fingerprint(current)[:31]}{self._fingerprint({**current, **fields})[:31]}"
        await self.call("crm.lead.update", {"id": lead_id, "fields": fields})
        log.info("bitrix24 lead %s updated for %s", lead_id, card.key)
        await self._remember(card, "crm.lead.get", lead_id)
        return lead_id

    @property
    def managed_statuses(self) -> set[str]:
        return {"NEW", *self.status_map.values()}

    # ------------------------------------------------------------------ who works with the card
    @staticmethod
    def _fingerprint(current: dict[str, Any], exact: bool = False) -> str:
        """The state of a card. Tags and spaces of the comment do not count: Bitrix24 may store them in another form
        than they were sent. exact: the way it was counted before 24.12.2026, for cards written earlier."""
        parts = [str(current.get(k) or "") for k in
                 ("TITLE", "STATUS_ID", "STAGE_ID", "ASSIGNED_BY_ID", "OPPORTUNITY", "COMMENTS")]
        if not exact:
            parts += [str(current[k]) for k in FIELDS if current.get(k) and k not in ("UF_CRM_LA_CLASS", "UF_CRM_LA_MISSING")]
            parts[5] = "".join(html.unescape(re.sub(r"<[^>]*>|\[/?\w+\]", " ", parts[5])).split())
        return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()

    def _check_not_taken(self, card: LeadCard, current: dict[str, Any], crm_id: str) -> None:
        """The agent fills the card only until a person starts to work with it."""
        if not card.track:
            return
        if not card.fingerprint and "ORIGIN_ID" in current and current["ORIGIN_ID"] != card.key:
            raise CRMTakenByManager(crm_id, missing=True)  # another portal has somebody else's deal under this number
        seen = self._fingerprint(current)
        if card.fingerprint and card.fingerprint.startswith("?"):
            # The last update was not confirmed: the card is either as before it or as it was meant to be.
            if seen[:31] not in (card.fingerprint[1:32], card.fingerprint[32:]):
                raise CRMTakenByManager(crm_id)
        elif card.fingerprint and card.fingerprint not in (seen, self._fingerprint(current, exact=True)):
            raise CRMTakenByManager(crm_id)

    async def _remember(self, card: LeadCard, method: str, crm_id: str) -> None:
        """Read the card back: Bitrix24 may store the text in a slightly different form."""
        if card.track:
            try:
                card.fingerprint = self._fingerprint(await self.call(method, {"id": crm_id}) or {})
            except CRMError as exc:
                if not (card.fingerprint or "").startswith("?"):
                    card.fingerprint = None  # after an update the states before and after it are kept instead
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
        if contact_id is None and card.retry:
            made = await self.call("crm.contact.list", {
                "filter": {"ORIGINATOR_ID": self.originator_id, "ORIGIN_ID": card.key}, "select": ["ID"]})
            contact_id = str(made[0]["ID"]) if made else None  # the contact was created, only the deal failed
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
            result = await self._add("crm.contact.add", {"fields": fields}, card.key)
            return str(result)
        current = await self.call("crm.contact.get", {"id": contact_id}) or {}
        ours = str(current.get("ORIGINATOR_ID") or "") == self.originator_id
        if ours and card.phone and not (current.get("PHONE") or []):
            # The phone came later: if the company already knows this customer, the deal goes to him.
            known = await self._find_contact_by_phone(card.phone)
            if known and known != contact_id:
                return known
        known_name = str(current.get("NAME") or "")
        if not ours or (known_name and not known_name.startswith("Клиент из ")):
            fields.pop("NAME", None)  # entered or corrected by a person: not ours to change
        if card.phone and not self._has_phone_in(current, card.phone):
            # Our own contact: the corrected number replaces the old one. A foreign one: it is added.
            fields["PHONE"] = (self._replace_phone(current, card.phone) if ours
                               else [{"VALUE": card.phone, "VALUE_TYPE": "WORK"}])
        if fields:
            await self.call("crm.contact.update", {"id": contact_id, "fields": fields})
        return contact_id

    async def _portal_fields(self) -> set[str]:
        """The fields made by `leadagent bitrix-setup`; without them everything goes into the comment, as before."""
        if self.own_fields is None:
            try:
                rows = await self.call("crm.deal.userfield.list", {}) or []
                self.own_fields = {r["FIELD_NAME"] for r in rows if isinstance(r, dict) and r.get("FIELD_NAME") in FIELDS}
            except CRMError as exc:
                log.warning("could not read the deal fields: %s", exc)
                return set()
        return self.own_fields

    def _own_values(self, card: LeadCard) -> dict[str, str]:
        f = card.fields
        labels = {"HOT": "Горячая", "WARM": "Тёплая", "COLD": "Холодная"}
        values = {
            "UF_CRM_LA_CLASS": labels.get(card.qualification, card.qualification), "UF_CRM_LA_PRODUCT": f.get("product_details") or "",
            "UF_CRM_LA_QUANTITY": f.get("quantity") or "", "UF_CRM_LA_CITY": card.city or "",
            "UF_CRM_LA_DEADLINE": f.get("deadline_text") or {"today": "сегодня", "this_week": "на этой неделе", "planning": "позже"}.get(
                str(f.get("urgency")), ""),
            "UF_CRM_LA_COMPANY": f.get("company") or "", "UF_CRM_LA_TERMS": "; ".join(str(f[k]) for k in ("asks_terms", "wishes") if f.get(k)), "UF_CRM_LA_MISSING": ", ".join(card.missing),
            "UF_CRM_LA_CHANNEL": {"telegram": "Telegram", "whatsapp": "WhatsApp"}.get(card.source, card.source)}
        return {k: str(v) for k, v in values.items() if k in (self.own_fields or set())}

    def _deal_fields(self, card: LeadCard) -> dict[str, Any]:
        own = self._own_values(card)
        if own:  # the request is in the fields, the comment keeps the conversation only
            comments = "<b>Переписка:</b><br>" + html.escape(card.transcript).replace("\n", "<br>")
        else:
            comments = self._comments(card)
            if card.city:
                comments = f"<b>Город:</b> {html.escape(card.city)}<br>" + comments
            if card.fields.get("company"):
                comments = f"<b>Компания:</b> {html.escape(str(card.fields['company']))}<br>" + comments
        fields: dict[str, Any] = {
            "TITLE": (("ГОРЯЧАЯ: " if card.qualification == "HOT" else "") + card.short) if own and card.short else card.title,
            "COMMENTS": comments,
            **own,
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
        await self._portal_fields()
        deal_id = crm_deal_id or await self.find_deal(card.key)
        stage = self.deal_stage_map.get(card.stage) if card.stage else None
        fields = self._deal_fields(card)
        if deal_id is None:
            contact_id = await self._upsert_contact(card, None)
            if contact_id:
                fields["CONTACT_ID"] = contact_id
            if stage:
                fields["STAGE_ID"] = stage
            result = await self._add("crm.deal.add", {"fields": fields, "params": {"REGISTER_SONET_EVENT": "Y"}}, card.key)
            log.info("bitrix24 deal %s created for %s", result, card.key)
            await self._call_task(card, str(result), stage, before="")
            await self._remember(card, "crm.deal.get", str(result))
            return str(result)
        current = await self._get("crm.deal.get", deal_id)
        self._check_not_taken(card, current, deal_id)
        contact_id = await self._upsert_contact(card, str(current.get("CONTACT_ID") or "") or None)
        if contact_id and str(current.get("CONTACT_ID") or "") != contact_id:
            fields["CONTACT_ID"] = contact_id
        # Same rule as for leads: once the manager has moved the deal on, the agent leaves the stage alone.
        if stage and str(current.get("STAGE_ID") or "NEW") in {"NEW", *self.deal_stage_map.values()}:
            fields["STAGE_ID"] = stage
        if card.track:
            card.fingerprint = f"?{self._fingerprint(current)[:31]}{self._fingerprint({**current, **fields})[:31]}"
        await self.call("crm.deal.update", {"id": deal_id, "fields": fields})
        log.info("bitrix24 deal %s updated for %s", deal_id, card.key)
        await self._call_task(card, deal_id, fields.get("STAGE_ID"), before=str(current.get("STAGE_ID") or ""))
        await self._remember(card, "crm.deal.get", deal_id)
        return deal_id

    async def _call_task(self, card: LeadCard, deal_id: str, stage: str | None, before: str) -> None:
        """A task with a deadline when the request becomes ready, once: the deal has just moved to that stage."""
        if not self.own_fields or card.stage not in ("Done", "Handoff") or not stage or stage == before or card.due is None:
            return
        phone = f" {card.phone}" if card.phone else ""
        try:
            await self.call("crm.activity.todo.add", {
                "ownerTypeId": 2, "ownerId": int(deal_id), "deadline": card.due.isoformat(timespec="seconds"),
                "title": f"Позвонить клиенту{phone}" if phone or card.stage == "Done" else "Ответить клиенту в чате",
                "description": f"{card.short}\n{'Подготовить КП.' if card.stage == 'Done' else 'Клиент ждёт ответа менеджера.'}".strip(),
                **({"responsibleId": self.manager_user_id} if self.manager_user_id else {})})
        except CRMError as exc:
            log.warning("no task for deal %s: %s", deal_id, exc)  # the deal itself is written, that is what matters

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
