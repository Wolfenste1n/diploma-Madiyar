"""Cases found by the review of the reliability and dialogue fixes."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest
from sqlalchemy import select

from leadagent.channels.base import CollectingSender, InboundMessage, OutboundMessage
from leadagent.channels.telegram import TelegramError, _is_outage
from leadagent.container import Container
from leadagent.core.notify import WorkHours
from leadagent.core.phrases import GAVE_UP
from leadagent.core.service import store_inbound
from leadagent.core.textutil import bare_prices, deadline_in, money_amounts, without_dates
from leadagent.crm.base import CRMError
from leadagent.crm.bitrix24 import Bitrix24CRM
from leadagent.db.models import Conversation, CrmSync, Message
from leadagent.llm.scripted import ScriptedLLM, make_output
from leadagent.queue import LOCK_PREFIX
from leadagent.worker import Worker
from tests.conftest import say
from tests.unit.test_bitrix24 import card, portal_crm
from tests.unit.test_dialogue_fixes import RULES, ready, shop  # noqa: F401
from tests.unit.test_reliability import redis_queue

TODAY = date(2026, 12, 23)
Shop = tuple[Container, ScriptedLLM]


@pytest.mark.parametrize("text", ["Ок, позвоните мне сегодня", "Ок, пришлите счёт", "Ок, жду звонка после обеда"])
async def test_request_after_done_reaches_the_manager(shop: Shop, text: str) -> None:  # noqa: F811
    c, llm = shop
    await ready(c, llm)
    await say(c, "Да")
    r = await say(c, text)
    assert text in c.notifier.sent[-1] and r.reply != RULES.msg("thanks_reply")


async def test_two_messages_after_done_make_one_new_request(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await ready(c, llm)
    await say(c, "Да")
    ids = []
    for n, text in enumerate(("Нужен праймер", "20 ведер")):
        async with c.sessionmaker() as s:
            m = await store_inbound(s, InboundMessage(channel="telegram", chat_id="u1", message_id=f"q{n}", text=text))
            assert m is not None
            ids.append(m.id)
            await s.commit()
    llm.answers = [make_output("Принял.", intent="buy", product_category="waterproofing", product_details="праймер"),
                   make_output("Принял.", intent="buy", quantity="20 ведер")]
    first, second = [await c.engine.handle_message(i) for i in ids]
    assert first.conversation_id == second.conversation_id
    assert "праймер" in second.fields["product_details"] and second.fields["quantity"].startswith("20")


def test_amounts_do_not_cross_lines() -> None:
    assert money_amounts("Толщина 50\n15 тысяч тенге") == ["15000"]
    assert money_amounts("всего 1 450 000 тг") == ["1450000"] and money_amounts("41 000 тенге") == ["41000"]
    assert bare_prices("Пеноплекс стоит 41000") and not bare_prices("Размер по 1200 мм")


async def test_short_correction_after_no_is_used(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await ready(c, llm)
    llm.answers = [make_output("Исправил.", intent="buy", city="Астана")]
    r = await say(c, "Нет, город Астана")
    assert "what_to_fix" not in r.flags and r.fields["city"] == "Астана"


def test_starting_database_is_an_outage() -> None:
    starting = type("CannotConnectNowError", (Exception,), {"__module__": "asyncpg.exceptions"})
    assert _is_outage(starting("the database system is starting up"))
    assert not _is_outage(ValueError("bad update")) and not _is_outage(TelegramError("403", code=403))
    assert _is_outage(TelegramError("429", code=429))


@pytest.mark.parametrize(("text", "expected"), [
    ("не сегодня, а завтра", "this_week"), ("завтра, в декабре уже брали", "this_week"), ("завтра, адрес 8 марта 24", "this_week"),
    ("адрес: улица 8 марта 24, офис 5", ""), ("в декабре уже брали у вас", ""), ("к 25.12", "this_week"), ("до 15.01", "planning"),
    ("через 2-3 дня", "this_week"), ("через 7-10 дней", "planning"), ("к 15 мая", "planning"), ("к 15 июля", "planning"),
    ("срочно", "today"), ("не срочно", "planning"), ("трубка 22.13 мм", ""),
])
def test_deadlines(text: str, expected: str) -> None:
    assert deadline_in(text, TODAY) == expected


async def test_open_warehouse_and_urgent_need(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Да.", intent="buy", product_category="xps", product_details="пеноплекс", urgency="today")]
    r = await say(c, "Склад открыт? Нужен срочно пеноплекс, 87015556677")
    assert r.fields["urgency"] == "today" and r.qualification == "HOT"


class Down(CollectingSender):
    down = True

    async def send(self, msg: OutboundMessage) -> str | None:
        if self.down:
            raise TelegramError("network")
        return await super().send(msg)


async def test_note_is_kept_until_telegram_answers(container: Container) -> None:
    sender = Down("telegram")
    container.notifier.telegram, container.notifier.manager_chat_id = sender, "500"
    await say(container, "Позовите менеджера, 87011234567")
    assert not sender.sent
    sender.down = False
    crm_notes = len(container.crm_sync.crm.notifications)  # type: ignore[attr-defined]
    assert await container.notifier.send_waiting() == 1
    assert len(container.crm_sync.crm.notifications) == crm_notes  # type: ignore[attr-defined]  # the CRM has it already
    assert "+77011234567" in sender.sent[-1].text
    assert await container.notifier.send_waiting() == 0 and await container.crm_sync.retry_notes() == 0


async def test_unexpected_crm_answer_does_not_hide_the_lead(container: Container) -> None:
    async def broken(*args: Any) -> str:
        raise KeyError("result")

    container.crm_sync.crm.upsert_lead = broken  # type: ignore[method-assign]
    await say(container, "Позовите менеджера, 87011234567")
    assert "+77011234567" in container.notifier.sent[-1]


async def test_promise_to_send_the_number_is_not_a_refusal(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="100 м2",
                               city="Караганда", urgency="this_week")] + [make_output("Принял.", intent="buy")] * 5
    await say(c, "Нужен пеноплекс 50 мм, 100 м2, Караганда, на этой неделе")
    for text in ("А НДС есть?", "А доставка есть?", "сейчас скину номер", "минуту"):
        r = await say(c, text)
        assert r.handoff_reason is None, text


async def test_late_quantity_replaces_the_mark(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")] * 5
    await say(c, "Нужен пеноплекс 50 мм")
    await say(c, "посмотрим")
    r = await say(c, "там видно будет")
    assert r.fields["quantity"] == GAVE_UP
    assert (await say(c, "40 листов")).fields["quantity"] == "40 листов"


async def test_outdated_message_is_not_answered_again(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    async with c.sessionmaker() as s:
        old = await store_inbound(s, InboundMessage(channel="telegram", chat_id="u1", message_id="old", text="Нужен клей"))
        assert old is not None
        old.created_at -= timedelta(minutes=30)
        await s.commit()
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")]
    await say(c, "Нужен пеноплекс 50 мм")
    assert await Worker(c).requeue_unanswered() == 0


async def test_given_up_message_is_not_tried_after_every_start(container: Container, monkeypatch: pytest.MonkeyPatch) -> None:
    async def boom(message_id: Any) -> None:
        raise RuntimeError("bug")

    monkeypatch.setattr(container.engine, "handle_message", boom)
    async with container.sessionmaker() as s:
        m = await store_inbound(s, InboundMessage(channel="telegram", chat_id="1", message_id="1:1", text="x"))
        assert m is not None
        await s.commit()
        await Worker(container).process({"kind": "inbound", "message_id": str(m.id), "attempts": 2})
    assert await Worker(container).requeue_unanswered(min_age=timedelta(0)) == 0


@pytest.mark.parametrize(("text", "expected"), [("Да нет", False), ("Да, отмените", None), ("Да, и праймер тоже", None),
                                                ("👍🏻", True), ("Жақсы, рахмет", True), ("Да, буду ждать звонка", True)])
def test_agreement_edge_cases(text: str, expected: bool | None) -> None:
    assert RULES.confirmation(text) is expected


async def test_smaller_number_inside_the_old_one(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await ready(c, llm)
    llm.answers = [make_output("Исправил.", intent="buy", quantity="100 м2")]
    assert (await say(c, "Да, но нужно 10 м2")).fields["quantity"] == "10 м2"


async def test_refused_deal_does_not_multiply_contacts() -> None:
    crm, portal = portal_crm()
    real = crm.call
    refuse = True

    async def call(method: str, params: dict) -> object:
        if method == "crm.deal.add" and refuse:
            raise CRMError("crm.deal.add: ACCESS_DENIED", retryable=False)
        return await real(method, params)

    crm.call = call  # type: ignore[method-assign,assignment]
    c = card(name="Ерлан")
    for attempt in range(3):
        c.retry = attempt > 0
        with pytest.raises(CRMError):
            await crm.upsert_lead(c)
    refuse = False
    await crm.upsert_lead(c)
    assert len(portal.contacts) == 1 and len(portal.deals) == 1


async def test_name_corrected_by_the_manager_stays() -> None:
    crm, portal = portal_crm()
    deal = await crm.upsert_lead(card(name="erlan_88"))
    (contact,) = portal.contacts.values()
    contact["NAME"] = "Ерлан Сапаров"
    await crm.upsert_lead(card(name="erlan_88"), deal)
    assert contact["NAME"] == "Ерлан Сапаров"


@pytest.mark.parametrize("known_portal", ["bitrix24", None])
async def test_new_portal_gets_the_deal_again(container: Container, llm: ScriptedLLM, known_portal: str | None) -> None:
    """The demo portal ended and another one is connected: the old deal number means nothing there."""
    llm.answers = [make_output("Принял.", intent="buy", product_category="boilers")] * 2
    container.engine.progressive_crm = True
    old, first = portal_crm()
    container.crm_sync.crm = old
    await say(container, "Нужен котёл")
    assert len(first.deals) == 1
    if known_portal:  # written before portals were told apart
        async with container.sessionmaker() as s:
            (await s.execute(select(CrmSync))).scalar_one().crm = known_portal
            await s.commit()
    new, second = portal_crm()
    new.portal_id = Bitrix24CRM("https://new.bitrix24.kz/rest/1/x").portal_id
    container.crm_sync.crm = new
    await say(container, "для дома")
    assert len(second.deals) == 1
    async with container.sessionmaker() as s:
        row = (await s.execute(select(CrmSync))).scalar_one()
        assert row.status == "ok" and row.crm == new.portal_id and "bitrix24.kz" not in row.crm


async def test_lost_answer_to_an_update_is_not_a_manager(container: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Принял.", intent="buy", product_category="boilers")] * 3
    container.engine.progressive_crm = True
    crm, portal = portal_crm()
    container.crm_sync.crm = crm
    await say(container, "Нужен котёл")
    real, lost = crm.call, [True]

    async def call(method: str, params: dict) -> object:
        out = await real(method, params)
        if method == "crm.deal.update" and lost and lost.pop():
            raise CRMError("crm.deal.update: ReadTimeout")
        return out

    crm.call = call  # type: ignore[method-assign,assignment]
    await say(container, "для дома")
    await say(container, "120 м2")
    async with container.sessionmaker() as s:
        assert (await s.execute(select(CrmSync.status))).scalar_one() == "ok"


async def test_number_written_while_the_bot_is_stopped_is_saved(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")]
    r = await say(c, "Нужен пеноплекс 50 мм")
    async with c.sessionmaker() as s:
        conv = await s.get(Conversation, r.conversation_id)
        assert conv is not None
        conv.auto_reply = False
        await s.commit()
    r = await say(c, "Перезвоните мне 87015556677")
    assert r.fields["phone"] == "+77015556677" and any("+77015556677" in n for n in c.notifier.sent)


async def test_start_releases_the_locks_of_a_killed_worker() -> None:
    q = redis_queue()
    await q.redis.set(LOCK_PREFIX + "conv", "dead", ex=120)
    await q.recover()
    assert await q.redis.get(LOCK_PREFIX + "conv") is None


def test_size_next_to_a_house_is_kept() -> None:
    assert "50 мм" in without_dates("пеноплекс на дом 50 мм")


async def test_handoff_after_a_reminder_returns_by_time(shop: Shop) -> None:  # noqa: F811
    from leadagent.db.models import Handoff
    c, llm = shop
    r = await say(c, "Позовите менеджера")
    async with c.sessionmaker() as s:
        conv = await s.get(Conversation, r.conversation_id)
        h = (await s.execute(select(Handoff))).scalar_one()
        assert conv is not None and conv.last_inbound_at is not None
        conv.followup_sent_at = conv.last_inbound_at - timedelta(hours=6)
        conv.last_inbound_at -= timedelta(hours=5)
        h.created_at -= timedelta(hours=5)
        await s.commit()
    llm.answers = [make_output("Какой материал нужен?", intent="other")]
    r = await say(c, "Есть кто?")
    assert "handoff_released_by_time" in r.flags


async def test_night_note_is_in_the_database(container: Container) -> None:
    container.notifier.telegram = sender = CollectingSender("telegram")
    container.notifier.manager_chat_id = "500"
    closed = WorkHours(defer_outside=True, days=frozenset())
    container.notifier.hours = closed
    await container.notifier.notify("Новый лид WARM", urgent=False)
    assert not sender.sent and not container.notifier.deferred and await container.notifier.send_waiting() == 0
    container.notifier.hours = WorkHours(defer_outside=False)  # as after a restart in the morning
    container.notifier.hours.is_open = lambda now=None: True  # type: ignore[method-assign,misc]
    assert await container.notifier.send_waiting() == 1 and "WARM" in sender.sent[-1].text


async def test_failed_note_is_not_sent_every_minute(container: Container) -> None:
    sender = Down("telegram")
    container.notifier.telegram, container.notifier.manager_chat_id = sender, "500"
    tries: list[int] = []
    real = container.notifier._telegram

    async def count(text: str) -> bool:
        tries.append(1)
        return await real(text)

    container.notifier._telegram = count  # type: ignore[method-assign]
    await container.notifier.notify("Новый лид HOT")
    for _ in range(10):
        await container.notifier.send_waiting()
    assert len(tries) == 2  # at once and one retry; the next one is after a pause


async def test_message_for_a_finished_chat_is_found_after_an_outage(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await ready(c, llm)
    await say(c, "Да")
    async with c.sessionmaker() as s:
        assert await store_inbound(s, InboundMessage(channel="telegram", chat_id="u1", message_id="z", text="Не 100, а 200 м2"))
        await s.commit()
    assert await Worker(c).requeue_unanswered(min_age=timedelta(0)) == 1


async def test_outdated_file_goes_to_the_manager(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    async with c.sessionmaker() as s:
        old = await store_inbound(s, InboundMessage(channel="telegram", chat_id="u1", message_id="old", text="Нужен клей"))
        assert old is not None
        old.created_at -= timedelta(minutes=30)
        await s.commit()
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")]
    await say(c, "Нужен пеноплекс 50 мм")
    assert await Worker(c).requeue_unanswered() == 0
    assert "Нужен клей" in c.notifier.sent[-1]
    async with c.sessionmaker() as s:
        assert (await s.get(Message, old.id)).processed_at is not None  # type: ignore[union-attr]


async def test_foreign_deal_with_the_same_number_is_not_touched() -> None:
    from leadagent.crm.base import CRMTakenByManager
    crm, portal = portal_crm()
    portal.deals["50"] = {"ID": "50", "ORIGIN_ID": None, "TITLE": "Чужая сделка", "STAGE_ID": "NEW", "COMMENTS": "важно"}
    c = card(name="Ерлан")
    c.track = True
    with pytest.raises(CRMTakenByManager) as exc:
        await crm.upsert_lead(c, "50")
    assert exc.value.missing and portal.deals["50"]["TITLE"] == "Чужая сделка"


@pytest.mark.parametrize("applied", [True, False])
async def test_manager_edit_after_an_unconfirmed_update_is_kept(applied: bool) -> None:
    from leadagent.crm.base import CRMTakenByManager
    crm, portal = portal_crm()
    c = card(name="Ерлан")
    c.track = True
    deal = await crm.upsert_lead(c)
    real = crm.call

    async def call(method: str, params: dict) -> object:
        if method == "crm.deal.update":
            if applied:
                await real(method, params)
            raise CRMError("crm.deal.update: 503")
        return await real(method, params)

    crm.call = call  # type: ignore[method-assign,assignment]
    c.transcript = "новая переписка"
    with pytest.raises(CRMError):
        await crm.upsert_lead(c, deal)
    crm.call = real  # type: ignore[method-assign]
    keep = c.fingerprint
    await crm.upsert_lead(c, deal)  # nobody touched it: goes on in both cases
    c.fingerprint = keep
    portal.deals[deal]["COMMENTS"] = "Звонил, ждёт КП"
    with pytest.raises(CRMTakenByManager):
        await crm.upsert_lead(c, deal)


@pytest.mark.parametrize(("text", "expected"), [
    ("Завтра скину объём, материал к 20 января", "planning"), ("на 12.5 м2", ""), ("доставка в Майкудук", ""), ("срочности нет", "planning"),
    ("до 25 числа", "this_week"), ("до 30-го", "this_week"), ("через двадцать дней", "planning"), ("он бес күн ішінде", "planning")])
def test_deadline_cases_of_the_second_review(text: str, expected: str) -> None:
    assert deadline_in(text, TODAY) == expected


async def test_new_product_with_an_invoice_is_a_new_request(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await ready(c, llm)
    done = await say(c, "Да")
    llm.answers = [make_output("Принял.", intent="buy", product_category="waterproofing", product_details="праймер", quantity="20 ведер")]
    r = await say(c, "Нужен праймер 20 ведер, выставьте счёт")
    assert r.conversation_id != done.conversation_id and "праймер" in r.fields["product_details"]


async def test_polite_words_after_done_do_not_disturb_the_manager(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await ready(c, llm)
    await say(c, "Да")
    n = len(c.notifier.sent)
    for text in ("Ок, понял", "Да, спасибо большое"):
        await say(c, text)
    assert len(c.notifier.sent) == n


@pytest.mark.parametrize("text", ["Ок, я подумаю", "Да, дорого", "Да, сто листов", "Да, самовывоз"])
def test_not_an_agreement(text: str) -> None:
    assert RULES.confirmation(text) is None


async def test_mark_of_the_agent_does_not_make_a_lead_hot(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")] * 4
    await say(c, "Нужен пеноплекс 50 мм, 87015556677")
    await say(c, "посмотрим")
    r = await say(c, "там видно будет")
    assert r.fields["quantity"] == GAVE_UP and r.qualification == "WARM"


def test_amounts_with_dots_and_rolls() -> None:
    assert money_amounts("1.450.000 тг") == ["1450000"]
    assert not bare_prices("2 рулона по 100 м2") and bare_prices("Стоит около 15 тысяч")
    assert "1.20" in without_dates("толщина 1.20")


async def test_new_before_the_first_message_is_processed(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    async with c.sessionmaker() as s:
        m = await store_inbound(s, InboundMessage(channel="telegram", chat_id="u1", message_id="q", text="Нужен пеноплекс 50 мм"))
        assert m is not None
        await s.commit()
    await c.engine.start_new("telegram", "u1", "Ерлан")
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")]
    r = await c.engine.handle_message(m.id)
    assert r.reply and "moved_to_current" in r.flags
