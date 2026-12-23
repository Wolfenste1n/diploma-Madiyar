"""Tests for the Bitrix24 adapter (HTTP mocked)."""

from __future__ import annotations

import json

import httpx
import pytest
import respx

from leadagent.crm.base import CRMError, LeadCard
from leadagent.crm.bitrix24 import Bitrix24CRM

HOOK = "https://demo.bitrix24.kz/rest/1/abc123"


def card(**over: object) -> LeadCard:
    base = dict(key="telegram:555:abcd1234", title="Telegram: Радиаторы отопления (WARM)", qualification="WARM",
                name="Ерлан", phone="+77011234567", city="Астана", summary="радиатор 10 секций",
                missing=[], source="telegram", transcript="Клиент: Нужен радиатор\nАгент: <b>Ок</b>",
                fields={"product_category": "radiators"})
    base.update(over)
    return LeadCard(**base)  # type: ignore[arg-type]


def body(call: respx.models.Call) -> dict:
    return json.loads(call.request.content)


# ----------------------------------------------------------------------------- Bitrix24


@respx.mock
async def test_creates_lead_when_not_found() -> None:
    respx.post(f"{HOOK}/crm.lead.list").mock(return_value=httpx.Response(200, json={"result": [], "total": 0}))
    add = respx.post(f"{HOOK}/crm.lead.add").mock(return_value=httpx.Response(200, json={"result": 501}))
    crm = Bitrix24CRM(HOOK + "/", manager_user_id=7, source_id="OTHER",
                      custom_fields={"qualification": "UF_CRM_LEAD_CLASS"}, backoff_s=0)
    assert await crm.upsert_lead(card()) == "501"
    fields = body(add.calls[0])["fields"]
    assert fields["ORIGIN_ID"] == "telegram:555:abcd1234" and fields["ORIGINATOR_ID"] == "leadagent"
    assert fields["PHONE"] == [{"VALUE": "+77011234567", "VALUE_TYPE": "WORK"}]
    assert fields["ASSIGNED_BY_ID"] == 7 and fields["SOURCE_ID"] == "OTHER"
    assert fields["UF_CRM_LEAD_CLASS"] == "WARM" and fields["ADDRESS_CITY"] == "Астана"
    assert "&lt;b&gt;Ок&lt;/b&gt;" in fields["COMMENTS"]  # customer and model text is escaped


@respx.mock
async def test_updates_existing_lead_without_duplicating_phone() -> None:
    respx.post(f"{HOOK}/crm.lead.list").mock(return_value=httpx.Response(200, json={"result": [{"ID": "77"}]}))
    respx.post(f"{HOOK}/crm.lead.get").mock(return_value=httpx.Response(
        200, json={"result": {"ID": "77", "PHONE": [{"VALUE": "8 701 123-45-67"}]}}))
    upd = respx.post(f"{HOOK}/crm.lead.update").mock(return_value=httpx.Response(200, json={"result": True}))
    add = respx.post(f"{HOOK}/crm.lead.add")
    crm = Bitrix24CRM(HOOK, backoff_s=0)
    assert await crm.upsert_lead(card()) == "77"
    assert not add.called
    assert "PHONE" not in body(upd.calls[0])["fields"]


@respx.mock
async def test_known_id_skips_lookup_and_adds_new_phone() -> None:
    lst = respx.post(f"{HOOK}/crm.lead.list")
    respx.post(f"{HOOK}/crm.lead.get").mock(return_value=httpx.Response(200, json={"result": {"ID": "5"}}))
    upd = respx.post(f"{HOOK}/crm.lead.update").mock(return_value=httpx.Response(200, json={"result": True}))
    assert await Bitrix24CRM(HOOK, backoff_s=0).upsert_lead(card(), crm_lead_id="5") == "5"
    assert not lst.called
    assert body(upd.calls[0])["fields"]["PHONE"][0]["VALUE"] == "+77011234567"


@respx.mock
async def test_rate_limit_is_retried() -> None:
    respx.post(f"{HOOK}/crm.lead.list").mock(side_effect=[
        httpx.Response(503, json={"error": "QUERY_LIMIT_EXCEEDED", "error_description": "Too many requests"}),
        httpx.Response(200, json={"result": []}),
    ])
    respx.post(f"{HOOK}/crm.lead.add").mock(return_value=httpx.Response(200, json={"result": 9}))
    assert await Bitrix24CRM(HOOK, backoff_s=0).upsert_lead(card()) == "9"


@respx.mock
async def test_auth_error_is_not_retried() -> None:
    route = respx.post(f"{HOOK}/crm.lead.list").mock(return_value=httpx.Response(
        401, json={"error": "INVALID_CREDENTIALS", "error_description": "Invalid request credentials"}))
    with pytest.raises(CRMError) as exc:
        await Bitrix24CRM(HOOK, backoff_s=0).upsert_lead(card())
    assert exc.value.retryable is False and route.call_count == 1


@respx.mock
async def test_notify_manager() -> None:
    route = respx.post(f"{HOOK}/im.notify.personal.add").mock(return_value=httpx.Response(200, json={"result": 1}))
    await Bitrix24CRM(HOOK, manager_user_id=7).notify_manager("Новый лид", crm_lead_id="501")
    sent = body(route.calls[0])
    assert sent["USER_ID"] == 7 and "/crm/lead/details/501/" in sent["MESSAGE"]
    await Bitrix24CRM(HOOK).notify_manager("без менеджера")  # no user id: nothing is sent
    assert route.call_count == 1


# ----------------------------------------------------------------------------- Ollama


@respx.mock
async def test_corrected_phone_replaces_the_old_one() -> None:
    respx.post(f"{HOOK}/crm.lead.get").mock(return_value=httpx.Response(
        200, json={"result": {"ID": "5", "PHONE": [{"ID": "31", "VALUE": "+77319081918", "VALUE_TYPE": "WORK"}]}}))
    upd = respx.post(f"{HOOK}/crm.lead.update").mock(return_value=httpx.Response(200, json={"result": True}))
    await Bitrix24CRM(HOOK, backoff_s=0).upsert_lead(card(), crm_lead_id="5")
    assert body(upd.calls[0])["fields"]["PHONE"] == [{"ID": "31", "VALUE": "+77011234567", "VALUE_TYPE": "WORK"}]


def deal_crm(entity: str = "deal") -> Bitrix24CRM:
    return Bitrix24CRM(HOOK, backoff_s=0, entity=entity, manager_user_id=7)


@respx.mock
async def test_auto_mode_uses_deals_on_a_simple_portal() -> None:
    respx.post(f"{HOOK}/crm.settings.mode.get").mock(return_value=httpx.Response(200, json={"result": 2}))
    respx.post(f"{HOOK}/crm.deal.list").mock(return_value=httpx.Response(200, json={"result": []}))
    respx.post(f"{HOOK}/crm.duplicate.findbycomm").mock(return_value=httpx.Response(200, json={"result": []}))
    contact = respx.post(f"{HOOK}/crm.contact.add").mock(return_value=httpx.Response(200, json={"result": 31}))
    deal = respx.post(f"{HOOK}/crm.deal.add").mock(return_value=httpx.Response(200, json={"result": 12}))
    lead = respx.post(f"{HOOK}/crm.lead.add").mock(return_value=httpx.Response(200, json={"result": 1}))
    crm = deal_crm("auto")
    deal_id = await crm.upsert_lead(card(stage="Collecting", city="Темиртау"))
    assert deal_id == "12" and crm.entity == "deal" and not lead.called
    c = body(contact.calls[0])["fields"]
    assert c["PHONE"] == [{"VALUE": "+77011234567", "VALUE_TYPE": "WORK"}] and c["ASSIGNED_BY_ID"] == 7
    d = body(deal.calls[0])["fields"]
    assert d["CONTACT_ID"] == "31" and d["STAGE_ID"] == "NEW" and d["ORIGIN_ID"] == "telegram:555:abcd1234"
    assert "Темиртау" in d["COMMENTS"]


@respx.mock
async def test_classic_portal_keeps_leads_in_auto_mode() -> None:
    respx.post(f"{HOOK}/crm.settings.mode.get").mock(return_value=httpx.Response(200, json={"result": 1}))
    respx.post(f"{HOOK}/crm.lead.list").mock(return_value=httpx.Response(200, json={"result": []}))
    respx.post(f"{HOOK}/crm.lead.add").mock(return_value=httpx.Response(200, json={"result": 77}))
    crm = deal_crm("auto")
    assert await crm.upsert_lead(card()) == "77" and crm.entity == "lead"


@respx.mock
async def test_deal_update_reuses_contact_and_respects_manager_stage() -> None:
    respx.post(f"{HOOK}/crm.deal.get").mock(return_value=httpx.Response(
        200, json={"result": {"ID": "12", "CONTACT_ID": "31", "STAGE_ID": "EXECUTING"}}))
    respx.post(f"{HOOK}/crm.contact.get").mock(return_value=httpx.Response(
        200, json={"result": {"ID": "31", "PHONE": [{"ID": "5", "VALUE": "+77319081918", "VALUE_TYPE": "WORK"}]}}))
    cupd = respx.post(f"{HOOK}/crm.contact.update").mock(return_value=httpx.Response(200, json={"result": True}))
    dupd = respx.post(f"{HOOK}/crm.deal.update").mock(return_value=httpx.Response(200, json={"result": True}))
    await deal_crm().upsert_lead(card(stage="Done", name="Ерлан"), crm_lead_id="12")
    assert body(cupd.calls[0])["fields"]["PHONE"] == [{"ID": "5", "VALUE": "+77011234567", "VALUE_TYPE": "WORK"}]
    assert body(cupd.calls[0])["fields"]["NAME"] == "Ерлан"
    d = body(dupd.calls[0])["fields"]
    assert "STAGE_ID" not in d and "CONTACT_ID" not in d  # the manager moved the deal on; same contact


@respx.mock
async def test_existing_contact_is_found_by_phone() -> None:
    respx.post(f"{HOOK}/crm.deal.list").mock(return_value=httpx.Response(200, json={"result": []}))
    respx.post(f"{HOOK}/crm.duplicate.findbycomm").mock(return_value=httpx.Response(
        200, json={"result": {"CONTACT": [44]}}))
    add_contact = respx.post(f"{HOOK}/crm.contact.add").mock(return_value=httpx.Response(200, json={"result": 1}))
    respx.post(f"{HOOK}/crm.contact.get").mock(return_value=httpx.Response(
        200, json={"result": {"ID": "44", "PHONE": [{"ID": "2", "VALUE": "+7 701 123 45 67"}]}}))
    respx.post(f"{HOOK}/crm.contact.update").mock(return_value=httpx.Response(200, json={"result": True}))
    deal = respx.post(f"{HOOK}/crm.deal.add").mock(return_value=httpx.Response(200, json={"result": 13}))
    await deal_crm().upsert_lead(card(name="Ерлан"))
    assert not add_contact.called and body(deal.calls[0])["fields"]["CONTACT_ID"] == "44"


@respx.mock
async def test_company_goes_to_lead_company_title() -> None:
    respx.post(f"{HOOK}/crm.lead.list").mock(return_value=httpx.Response(200, json={"result": []}))
    add = respx.post(f"{HOOK}/crm.lead.add").mock(return_value=httpx.Response(200, json={"result": 9}))
    await Bitrix24CRM(HOOK, backoff_s=0).upsert_lead(card(fields={"company": "ТОО Монтаж Строй"}))
    assert body(add.calls[0])["fields"]["COMPANY_TITLE"] == "ТОО Монтаж Строй"


async def test_card_changed_by_a_person_is_left_alone() -> None:
    from leadagent.crm.base import CRMTakenByManager
    deal = {"ID": "5", "TITLE": "", "STAGE_ID": "NEW", "ASSIGNED_BY_ID": "1", "COMMENTS": ""}
    updates: list[dict] = []
    crm = Bitrix24CRM("https://b24.example/rest/1/x", entity="deal")

    async def call(method: str, params: dict) -> object:
        if method == "crm.deal.add":
            deal.update({k: str(v) for k, v in params["fields"].items()})
            return 5
        if method == "crm.deal.update":
            updates.append(params["fields"])
            deal.update({k: str(v) for k, v in params["fields"].items()})
            return True
        return dict(deal) if method == "crm.deal.get" else []

    crm.call = call  # type: ignore[method-assign]
    c = card(phone=None, name=None)
    c.track = True
    assert await crm.upsert_lead(c) == "5" and c.fingerprint
    await crm.upsert_lead(c, "5")            # nobody touched it: the agent goes on
    assert len(updates) == 1
    deal["COMMENTS"] += " Звонил, ждёт КП"   # the manager's note, even under the same Bitrix24 user
    with pytest.raises(CRMTakenByManager):
        await crm.upsert_lead(c, "5")
    assert len(updates) == 1 and deal["COMMENTS"].endswith("Звонил, ждёт КП")
