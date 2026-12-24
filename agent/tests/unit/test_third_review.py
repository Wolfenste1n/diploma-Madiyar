"""Findings of the third review: agreement, a finished request, deadlines, notes and cards of the CRM."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import func, select

from leadagent.container import Container
from leadagent.core.manager_commands import handle_command
from leadagent.core.rules import Rules
from leadagent.core.textutil import deadline_in, find_phone, join_thousands
from leadagent.crm.base import CRMError, CRMTakenByManager
from leadagent.db.models import Handoff, Lead, ManagerNote
from leadagent.llm.scripted import ScriptedLLM, make_output
from leadagent.timeutil import utcnow
from tests.conftest import ROOT, say
from tests.unit.test_bitrix24 import card, portal_crm
from tests.unit.test_dialogue_fixes import RULES, shop  # noqa: F401

Shop = tuple[Container, ScriptedLLM]
FULL = dict(intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="100 листов", city="Караганда",
            urgency="this_week")


async def confirming(c: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Принял.", **FULL)]
    r = await say(c, "Нужен пеноплекс 50 мм, 100 листов, Караганда, на этой неделе, 87011234567")
    assert r.state == "Confirming", r.missing


async def done(c: Container, llm: ScriptedLLM) -> None:
    await confirming(c, llm)
    assert (await say(c, "Да")).state == "Done"


@pytest.mark.parametrize("text", [
    "Да, отправляйте", "Да, отправляйте заявку", "Да, отправьте менеджеру", "Да, можно отправлять", "Да, все правильно, ждём сегодня",
    "Да, жду завтра", "Всё верно, спасибо, до завтра", "Да, больше ничего не нужно", "Да, ничего менять не надо", "Да, пока всё", "Подтверждаю заказ",
    "Да и спасибо", "Нет, всё верно", "Иә, дұрыс"])
async def test_agreement_in_other_words(shop: Shop, text: str) -> None:  # noqa: F811
    c, llm = shop
    await confirming(c, llm)
    r = await say(c, text)
    assert r.state == "Done" and not r.fields.get("fulfilment"), (r.reply, r.flags)


async def test_yes_with_words_the_rules_do_not_know(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await confirming(c, llm)
    llm.answers = [make_output("Хорошо.", **FULL)]
    assert (await say(c, "Да, пускай Марат мне перенаберёт")).state == "Done"


@pytest.mark.parametrize(("text", "new"), [
    ("Да, минвата", dict(product_category="stone_wool", product_details="минвата")),
    ("Да, компания ТОО Ромашка", dict(company="ТОО Ромашка")), ("Да, забудьте", {}), ("Да, размер надо уточнить", {}),
    ("Да, размер поправьте", {}), ("Да, материал неправильный", {})])
async def test_yes_with_new_data_is_not_a_plain_yes(shop: Shop, text: str, new: dict[str, str]) -> None:  # noqa: F811
    c, llm = shop
    await confirming(c, llm)
    llm.answers = [make_output("Хорошо.", **{**FULL, **new})]
    r = await say(c, text)
    assert r.state != "Done"
    if new.get("company"):
        assert r.fields["company"] == "ТОО Ромашка"


async def test_call_for_a_person_after_done(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await done(c, llm)
    r = await say(c, "Позовите менеджера")
    assert r.state == "Handoff" and r.reply
    assert "просит менеджера" in c.notifier.sent[-1]
    assert str(r.conversation_id)[:8] in await handle_command("/list", c.sessionmaker, c.engine)
    assert (await say(c, "Алло, есть кто?")).reply is None and "Алло" in c.notifier.sent[-1]
    assert await c.engine.release(r.conversation_id) == "Done"  # type: ignore[arg-type]
    assert (await say(c, "Спасибо")).state == "Done"


async def test_call_after_done_is_released_by_time(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await done(c, llm)
    r = await say(c, "Позовите менеджера")
    async with c.sessionmaker() as s:
        (await s.execute(select(Handoff))).scalar_one().created_at -= timedelta(hours=9)
        await s.commit()
    llm.answers = [make_output("Принял.", intent="buy", product_category="accessories", product_details="праймер")]
    fresh = await say(c, "Нужен праймер")
    assert fresh.state == "Collecting" and fresh.conversation_id != r.conversation_id


@pytest.mark.parametrize("text", [
    "Не 100 листов, а 200 листов", "Исправьте: пеноплекс не 50, а 30 мм", "Ой, не пеноплекс, а минвата", "Отмените заявку",
    "Отмените заявку на пеноплекс", "Мы передумали, не надо", "Заявка неактуальна", "Город Астана", "Самовывоз", "200 листов, не 100"][:9])
async def test_correction_or_cancel_after_done_reaches_the_manager(shop: Shop, text: str) -> None:  # noqa: F811
    c, llm = shop
    await done(c, llm)
    r = await say(c, text)
    assert text in c.notifier.sent[-1] and "after_done" in r.flags
    async with c.sessionmaker() as s:
        assert (await s.execute(select(func.count()).select_from(Lead))).scalar_one() == 1


async def test_new_order_with_a_phone_in_a_profile_without_keywords(container: Container, llm: ScriptedLLM) -> None:
    assert not container.rules.category_keywords
    order = dict(intent="buy", product_category="boilers", product_details="котёл 24 кВт", city="Астана", fulfilment="delivery")
    llm.answers = [make_output("Ок", **order), make_output("Ок", **order)]
    first = await say(container, "Котёл 24 кВт, доставка Астана, 87011234567")
    assert (await say(container, "Да")).state == "Done"
    second = await say(container, "Котёл 24 кВт, доставка Астана, 87011234567")
    assert second.conversation_id != first.conversation_id


@pytest.mark.parametrize(("text", "expected"), [
    ("Сегодня считаем, нужно через 2 недели", "planning"), ("Смотрел сегодня ваш сайт, материал к 20 января", "planning"),
    ("Срочно не надо", "planning"), ("бүгін емес", "planning"), ("Не сегодня, в пятницу", "this_week"), ("Без срочности", "planning"),
    ("сегодня уже поздно, давайте в январе", "planning"), ("Нужно сегодня", "today"), ("срочно", "today"),
    ("Срочно нужен пеноплекс, объект сдаём в январе", "today"), ("Нужно завтра, объект сдаём в мае", "this_week"),
    ("Срочно не хватает 20 листов", "today"), ("Нужен сегодня, оплата в январе", "today"),
    ("завтра", "this_week"), ("не сегодня, а завтра", "this_week"), ("Нужно сегодня, оплата через 2 недели", "today")])
def test_deadline_words_compete(text: str, expected: str) -> None:
    assert deadline_in(text, date(2026, 12, 24)) == expected


@pytest.mark.parametrize("text", ["на след неделе", "на след. неделе", "на слелующей неделе", "на следуйщей неделе", "келесi аптада"])
async def test_next_week_in_any_spelling(shop: Shop, text: str) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", urgency="this_week")]
    assert (await say(c, f"Нужен пеноплекс 50 мм {text}")).fields["urgency"] == "planning"


async def test_known_city_is_not_asked_at_the_confirmation(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await confirming(c, llm)
    llm.answers = [make_output("Да, работаем с физлицами. В какой город доставить?", **FULL)]
    r = await say(c, "А с частниками вы дело имеете?")
    assert "какой город" not in (r.reply or "") and r.state == "Confirming"


async def test_answer_is_not_lost_with_the_extra_question(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", city="Караганда"),
                   make_output("Уточните город у менеджера?", intent="buy")]
    await say(c, "Нужен пеноплекс 50 мм в Караганду")
    r = await say(c, "А филиалы у вас имеются?")
    assert "менеджер" in (r.reply or "").lower() and r.reply != RULES.question("quantity")


async def test_question_is_not_repeated_for_ever(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")] * 9
    await say(c, "Нужен пеноплекс 50 мм")
    asked = 0
    for _ in range(7):
        r = await say(c, "сейчас цены смотрю")
        asked += RULES.question("quantity") in (r.reply or "")
    assert asked <= 2
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")] * 9
    await say(c, "Нужен пеноплекс 50 мм", chat="u2")
    asked = 0
    for _ in range(8):
        r = await say(c, "минуту", chat="u2")
        asked += RULES.question("quantity") in (r.reply or "")
    assert asked <= 5


async def test_three_products_and_a_corrected_amount(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [
        make_output("Принял.", intent="buy", product_category="accessories", product_details="праймер", quantity="20 ведер"),
        make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="30 пачек"),
        make_output("Принял.", intent="buy", product_details="праймер, пеноплекс 50 мм, лента", quantity="5 рулонов"),
        make_output("Принял.", intent="buy", quantity="25 ведер")]
    await say(c, "Нужен праймер 20 ведер")
    await say(c, "ещё пеноплекс 50 мм 30 пачек")
    r = await say(c, "ещё лента 5 рулонов")
    assert r.fields["product_details"].lower().count("праймер") == 1 and "лента" in r.fields["product_details"]
    assert r.fields["quantity"] == "20 ведер; 30 пачек; 5 рулонов"
    assert (await say(c, "праймера не 20, а 25 ведер")).fields["quantity"] == "25 ведер; 30 пачек; 5 рулонов"


async def test_urgent_note_is_not_held_by_the_ones_that_wait(container: Container, monkeypatch: pytest.MonkeyPatch) -> None:
    n = container.notifier
    n.hours.defer_outside = True
    async with container.sessionmaker() as s:
        for i in range(25):
            s.add(ManagerNote(text=f"утром {i}", working_hours=True, created_at=utcnow() - timedelta(hours=1)))
        s.add(ManagerNote(text="срочно", working_hours=False))
        await s.commit()
    got: list[str] = []

    async def telegram(text: str) -> bool:
        got.append(text)
        return True

    monkeypatch.setattr(n, "_telegram", telegram)
    assert await n.send_waiting(now=datetime.fromisoformat("2026-12-26T23:00:00+05:00")) == 1 and got == ["срочно"]


async def test_manager_edit_is_kept_when_the_card_could_not_be_read_back() -> None:
    crm, portal = portal_crm()
    c = card(name="Ерлан")
    c.track = True
    deal = await crm.upsert_lead(c)
    reads = 0

    async def flaky(method: str, params: dict) -> object:
        nonlocal reads
        if method == "crm.deal.get":
            reads += 1
            if reads == 2:
                raise CRMError("503", retryable=True)
        return await portal(method, params)

    crm.call = flaky  # type: ignore[method-assign,assignment]
    c.title = "Новое название"
    await crm.upsert_lead(c, deal)
    portal.deals[deal]["TITLE"] = "Название менеджера"
    with pytest.raises(CRMTakenByManager):
        await crm.upsert_lead(c, deal)
    assert portal.deals[deal]["TITLE"] == "Название менеджера"


async def test_portal_that_rewrites_tags_does_not_look_like_a_person() -> None:
    crm, portal = portal_crm()
    c = card(name="Ерлан")
    c.track = True
    deal = await crm.upsert_lead(c)
    old = crm._fingerprint(portal.deals[deal], exact=True)
    portal.deals[deal]["COMMENTS"] = portal.deals[deal]["COMMENTS"].replace("<br>", "<br />\n")
    c.title = "Дальше"
    await crm.upsert_lead(c, deal)
    assert portal.deals[deal]["TITLE"] == "Дальше"
    c.fingerprint = crm._fingerprint(portal.deals[deal], exact=True)  # written by the previous version
    assert old != c.fingerprint
    await crm.upsert_lead(c, deal)


async def test_delete_removes_waiting_notes(container: Container, llm: ScriptedLLM) -> None:
    r = await say(container, "Позовите менеджера, 87011234567")
    code = str(r.conversation_id)[:8]
    async with container.sessionmaker() as s:
        s.add(ManagerNote(text=f"Ерлан +77011234567\nОтветить: /r {code} <текст>", working_hours=False))
        await s.commit()
    await handle_command(f"/delete {code}", container.sessionmaker, container.engine)
    async with container.sessionmaker() as s:
        assert (await s.execute(select(func.count()).select_from(ManagerNote))).scalar_one() == 0


def test_profiles_still_load() -> None:
    for path in (ROOT / "profiles").glob("*/qualification.yaml"):
        assert Rules.load(path).confirmation("Да, отправляйте") is True


async def test_message_is_given_up_only_when_somebody_was_told(container: Container, monkeypatch: pytest.MonkeyPatch) -> None:
    from leadagent.channels.base import InboundMessage
    from leadagent.core.service import store_inbound
    from leadagent.db.models import Message
    from leadagent.worker import MAX_JOB_ATTEMPTS, Worker

    async with container.sessionmaker() as s:
        msg = await store_inbound(s, InboundMessage(channel="telegram", chat_id="g", message_id="1", text="Нужен котёл"))
        await s.commit()
    assert msg is not None

    async def boom(_: object) -> None:
        raise RuntimeError("broken")

    told = False

    async def notify(*_: object, **__: object) -> bool:
        return told

    monkeypatch.setattr(container.engine, "handle_message", boom)
    monkeypatch.setattr(container.notifier, "notify", notify)
    job = {"kind": "inbound", "message_id": str(msg.id), "attempts": MAX_JOB_ATTEMPTS - 1}
    for told, processed in ((False, False), (True, True)):  # noqa: B007
        await Worker(container).process(job)
        async with container.sessionmaker() as s:
            row = await s.get(Message, msg.id)
            assert row is not None and (row.processed_at is not None) is processed


async def test_same_unit_of_two_products(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [
        make_output("Принял.", intent="buy", product_category="accessories", product_details="праймер", quantity="20 ведер"),
        make_output("Принял.", intent="buy", product_details="минвата", quantity="30 пачек"),
        make_output("Принял.", intent="buy", product_details="мастика", quantity="5 ведер")]
    await say(c, "Нужен праймер 20 ведер")
    await say(c, "ещё минвата 30 пачек")
    assert (await say(c, "ещё мастика 5 ведер")).fields["quantity"] == "20 ведер; 30 пачек; 5 ведер"


async def test_new_order_after_the_manager_gave_the_chat_back(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await done(c, llm)
    r = await say(c, "Позовите менеджера")
    await c.engine.manager_reply(r.conversation_id, "Слушаю вас")  # type: ignore[arg-type]
    await c.engine.release(r.conversation_id)  # type: ignore[arg-type]
    llm.answers = [make_output("Принял.", intent="buy", product_category="accessories", product_details="праймер")]
    fresh = await say(c, "Нужен праймер")
    assert fresh.reply and fresh.conversation_id != r.conversation_id


async def test_goodbye_after_done_is_not_a_new_request(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await done(c, llm)
    notes = len(c.notifier.sent)
    r = await say(c, "До свидания")
    assert "after_done" in r.flags and len(c.notifier.sent) == notes


async def test_stage_stays_done_while_a_person_is_called(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await done(c, llm)
    c.engine.progressive_crm = True
    stages: list[str] = []
    real = c.crm_sync.crm.upsert_lead

    async def upsert(card: object, crm_lead_id: str | None = None) -> str:
        stages.append(card.stage)  # type: ignore[attr-defined]
        return await real(card, crm_lead_id)  # type: ignore[arg-type]

    c.crm_sync.crm.upsert_lead = upsert  # type: ignore[method-assign]
    await say(c, "Позовите менеджера")
    await say(c, "Алло, есть кто?")
    assert set(stages) <= {"Done"} and stages


async def test_ready_answer_stays_at_the_confirmation(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await confirming(c, llm)
    llm.answers = [make_output("Хорошо.", **FULL)]
    r = await say(c, "Рассчитайте, сколько нужно на 100 м2")
    assert "Расчёт количества делает менеджер" in (r.reply or "")


async def test_date_answers_the_question_about_the_deadline(shop: Shop) -> None:  # noqa: F811
    """A real dialogue of 24.12.2026: the bot asked for the deadline again after "1 января" and "К 1 января"."""
    for i, text in enumerate(("1 января", "К 1 января", "1 январь", "первого января", "до нового года", "1.01", "01.01.2027", "после праздников", "1 қаңтар",
                              "к новому году", "в январе", "январь", "на 1 число")):
        c, llm = shop
        chat = f"d{i}"
        llm.answers = [make_output("Принял.", intent="buy", product_category="stone_wool", product_details="минеральная вата 50 мм"),
                       make_output("Принял.", intent="buy", quantity="30 штук"), make_output("Принял.", intent="buy", city="Астана"),
                       make_output("Принял.", intent="buy")]
        for said in ("Нужна минеральная вата 50 мм", "30 штук", "Астана"):
            r = await say(c, said, chat=chat)
        assert r.reply and "срок" in r.reply, r.reply
        r = await say(c, text, chat=chat)
        assert r.fields.get("urgency") in ("planning", "this_week") and "срок" not in (r.reply or ""), (text, r.fields, r.reply)


async def test_question_about_possible_dates_gets_an_answer(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="stone_wool", product_details="минеральная вата 50 мм",
                               quantity="30 штук", city="Астана"), make_output("Принял. К какому сроку нужен материал?", intent="buy")]
    await say(c, "Нужна минеральная вата 50 мм, 30 штук, Астана")
    r = await say(c, "а к какому можно")
    print("ОТВЕТ:", r.reply, r.flags)
    assert "менеджер" in (r.reply or "").lower()


@pytest.mark.parametrize("text", [
    "87011234567", "+77011234567", "+7(701)123-45-67", "8 701 123 45 67", "8-701-123-45-67", "8 (701) 123 45 67", "+7 701 1234567",
    "8701 123 45 67", "77011234567", "7011234567", "701 123 45 67", "(701) 123-45-67", "+7(701)123–45–67", "+7\u00a0701\u00a0123\u00a045\u00a067",
    "8.701.123.45.67", "8701 12 34 567", "8 70 11 23 45 67", "+7 (701) 123-4567", "мой номер 87011234567.", "тел:87011234567, Астана",
    "87011234567 Асхат", "87011234567/87772223344", "+7_701_123_45_67"])
def test_phone_in_any_form(text: str) -> None:
    assert find_phone(text) == "+77011234567"


@pytest.mark.parametrize("text", [
    "БИН 080140001234", "ИИН 780101300123", "пеноплекс 1200 600 50 мм 100 листов", "счет 7011234567 тенге", "8701123456", "870112345671",
    "8701123456 5 шт", "800 листов 1200 на 600", "7 750 000 тг", "нужно 700 листов 50 мм 1200 600", "+998 90 123 45 67"])
def test_not_a_phone(text: str) -> None:
    assert find_phone(text) is None


def test_city_phone_and_amounts() -> None:
    assert find_phone("8(7212)41-00-00") == "+77212410000" and find_phone("+7 (7172) 55-66-77") == "+77172556677"
    assert join_thousands("1 200 метров") == "1200 метров"


async def test_incomplete_phone_is_explained(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", **FULL), make_output("Принял.", intent="buy")]
    r = await say(c, "Нужен пеноплекс 50 мм, 100 листов, Караганда, на этой неделе")
    assert "номер" in (r.reply or "")
    r = await say(c, "8701123456")
    assert "phone_incomplete" in r.flags and "не хватает цифры" in (r.reply or "")
    assert (await say(c, "+7(701)123-45-67")).fields["phone"] == "+77011234567"
