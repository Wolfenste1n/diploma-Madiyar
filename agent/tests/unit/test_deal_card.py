"""The deal as the manager sees it in Bitrix24: fields, title, task; and the one-time setup of the portal."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from leadagent.core.cards import short_line
from leadagent.core.notify import WorkHours
from leadagent.core.rules import Rules
from leadagent.crm.base import CRMError, LeadCard
from leadagent.crm.bitrix24 import Bitrix24CRM
from leadagent.crm.bitrix24_setup import FIELDS, STAGES, setup_portal
from tests.conftest import ROOT
from tests.unit.test_bitrix24 import HOOK, Portal

TZ = ZoneInfo("Asia/Almaty")


class SetUpPortal(Portal):
    """The portal of test_bitrix24 with fields, stages, layout and tasks."""

    def __init__(self, ready: bool = True) -> None:
        super().__init__()
        self.fields = set(FIELDS) if ready else set()
        self.stages = {k: "Старое имя" for k in STAGES}
        self.tasks: list[dict] = []
        self.layout: list | None = None
        self.no_layout = False

    async def __call__(self, method: str, params: dict) -> object:
        if method == "crm.deal.userfield.list":
            return [{"FIELD_NAME": f} for f in self.fields]
        if method == "crm.deal.userfield.add":
            self.fields.add("UF_CRM_" + params["fields"]["FIELD_NAME"])
            return 1
        if method == "crm.status.list":
            return [{"ID": k, "STATUS_ID": k, "NAME": v} for k, v in self.stages.items()]
        if method == "crm.status.update":
            self.stages[params["id"]] = params["fields"]["NAME"]
            return True
        if method.startswith("crm.deal.details.configuration"):
            if self.no_layout:
                raise CRMError("ACCESS_DENIED", retryable=False)
            self.layout = params.get("data") or self.layout
            return True
        if method == "crm.activity.todo.add":
            self.tasks.append(params)
            return {"id": len(self.tasks)}
        return await super().__call__(method, params)


def crm_with(portal: SetUpPortal) -> Bitrix24CRM:
    crm = Bitrix24CRM(HOOK, entity="deal", backoff_s=0, manager_user_id=1)
    crm.call = portal  # type: ignore[method-assign,assignment]
    return crm


def request(stage: str = "Collecting", **over: object) -> LeadCard:
    fields = {"product_details": "Пеноплекс 50 мм", "quantity": "20 листов", "urgency": "planning", "deadline_text": "к 10 января", "company": "ТОО Ромашка"}
    base: dict = dict(key="telegram:1:abcd", title="Telegram: XPS (HOT)", qualification="HOT", name="Асхат", phone="+77011234567", city="Караганда",
                      source="telegram", transcript="Клиент: привет\nАгент: <b>да</b>", fields=fields, stage=stage, short="Пеноплекс 50 мм, 20 листов, Караганда",
                      due=datetime(2026, 12, 28, 9, 15, tzinfo=TZ), track=True)
    return LeadCard(**{**base, **over})


async def test_request_is_in_the_fields_and_the_comment_is_the_conversation() -> None:
    portal = SetUpPortal()
    deal = portal.deals[await crm_with(portal).upsert_lead(request())]
    assert deal["TITLE"] == "ГОРЯЧАЯ: Пеноплекс 50 мм, 20 листов, Караганда"
    assert (deal["UF_CRM_LA_CLASS"], deal["UF_CRM_LA_DEADLINE"], deal["UF_CRM_LA_COMPANY"]) == ("Горячая", "к 10 января", "ТОО Ромашка")
    assert deal["COMMENTS"].startswith("<b>Переписка:</b>") and "&lt;b&gt;да" in deal["COMMENTS"] and "Караганда" not in deal["COMMENTS"]


async def test_portal_without_setup_keeps_the_long_comment() -> None:
    portal = SetUpPortal(ready=False)
    deal = portal.deals[await crm_with(portal).upsert_lead(request(stage="Done"))]
    assert deal["TITLE"] == "Telegram: XPS (HOT)" and "Караганда" in deal["COMMENTS"] and not portal.tasks
    assert not any(k.startswith("UF_") for k in deal)


async def test_task_is_made_once_when_the_request_is_ready() -> None:
    portal = SetUpPortal()
    crm, card = crm_with(portal), request()
    deal = await crm.upsert_lead(card)
    assert not portal.tasks
    card.stage = "Done"
    await crm.upsert_lead(card, deal)
    await crm.upsert_lead(card, deal)
    (task,) = portal.tasks
    assert task["ownerId"] == int(deal) and "+77011234567" in task["title"] and task["deadline"] == "2026-12-28T09:15:00+05:00"


async def test_handoff_moves_the_deal_and_asks_to_answer_in_the_chat() -> None:
    portal = SetUpPortal()
    crm, card = crm_with(portal), request(phone=None)
    deal = await crm.upsert_lead(card)
    card.stage = "Handoff"
    await crm.upsert_lead(card, deal)
    assert portal.deals[deal]["STAGE_ID"] == "PREPARATION" and [x["title"] for x in portal.tasks] == ["Ответить клиенту в чате"]


async def test_field_corrected_by_the_manager_is_not_overwritten() -> None:
    from leadagent.crm.base import CRMTakenByManager
    portal = SetUpPortal()
    crm, card = crm_with(portal), request()
    deal = await crm.upsert_lead(card)
    portal.deals[deal]["UF_CRM_LA_QUANTITY"] = "25 листов"
    with pytest.raises(CRMTakenByManager):
        await crm.upsert_lead(card, deal)


async def test_setup_can_be_run_twice() -> None:
    portal = SetUpPortal(ready=False)
    crm = crm_with(portal)
    first = await setup_portal(crm)
    assert portal.fields == set(FIELDS) and portal.stages == STAGES and portal.layout and len(first) == len(FIELDS) + len(STAGES) + 1
    assert await setup_portal(crm) == ["вид карточки сделки"]
    portal.no_layout = True
    assert "не изменён" in (await setup_portal(crm))[0]


@pytest.mark.parametrize(("now", "urgent", "expected"), [
    ("2026-12-25T10:00", True, "2026-12-25T10:15"), ("2026-12-25T10:00", False, "2026-12-25T12:00"),
    ("2026-12-25T17:55", True, "2026-12-28T09:15"), ("2026-12-26T12:00", False, "2026-12-28T09:15"), ("2026-12-28T03:00", True, "2026-12-28T09:15")])
def test_when_to_call(now: str, urgent: bool, expected: str) -> None:
    due = WorkHours().next_call(urgent, datetime.fromisoformat(now).replace(tzinfo=TZ))
    assert due.strftime("%Y-%m-%dT%H:%M") == expected


def test_short_line() -> None:
    rules = Rules.load(ROOT / "profiles" / "technical_insulation" / "qualification.yaml")
    assert short_line({"product_details": "Пеноплекс 50 мм", "quantity": "уточнит менеджер", "city": "Астана"}, rules) == "Пеноплекс 50 мм, Астана"
    assert short_line({"product_category": "xps"}, rules) and short_line({}, rules) == ""


def test_title_keeps_the_product_without_a_size() -> None:
    from leadagent.core.cards import short_line
    from tests.unit.test_dialogue_fixes import RULES
    assert short_line({"product_details": "Пеноплекс, размер уточнит менеджер", "quantity": "20 пачек", "city": "Караганда"}, RULES) == (
        "Пеноплекс, 20 пачек, Караганда")
