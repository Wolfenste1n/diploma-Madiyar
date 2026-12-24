"""Answers in the context of the dialogue: sizes, follow-up prices, questions without a ready answer, plain answers."""

from __future__ import annotations

from datetime import date

import pytest

from leadagent.container import Container
from leadagent.core.engine import _deadline_words, _own_gender, _without_lead_in
from leadagent.core.textutil import deadline_answer, detect_language, slang_sizes
from leadagent.llm.scripted import ScriptedLLM, make_output
from tests.conftest import say
from tests.unit.test_dialogue_fixes import shop  # noqa: F401

Shop = tuple[Container, ScriptedLLM]


@pytest.fixture
def seller(shop: Shop) -> Shop:  # noqa: F811
    """The profile with the settings of a shop: sizes are asked, questions do not stop the dialogue."""
    r = shop[0].rules
    r.model_handoff, r.fast_answers, r.size_slang = "soft", True, ["xps"]
    r.details_need = {"xps": {"pattern": r"\d", "ru": "Какая толщина нужна?", "kk": "Қандай қалыңдық керек?"}}
    r.messages["question_passed"] = "Передал вопрос менеджеру."
    r.unit_question = {"ru": "{n} — это листы или м²?"}
    r.questions_again = {"ru": {"quantity": "Сколько нужно?"}, "kk": {}}
    return shop


@pytest.mark.parametrize(("text", "expected"), [
    ("пеноплекс 5ка", "пеноплекс 50 мм"), ("пятёрка нужна", "50 мм нужна"), ("5 см", "50 мм"), ("10см вата", "100 мм вата"), ("2,5 см", "25 мм"),
    ("30 мм", "30 мм"), ("50х60 см", "50х60 см"), ("карта 5 кассир", "карта 5 кассир")])
def test_slang_sizes(text: str, expected: str) -> None:
    assert slang_sizes(text) == expected


@pytest.mark.parametrize(("text", "asked", "expected"), [
    ("К 1 января", True, "К 1 января"), ("ну наверное в апреле", True, "в апреле"), ("на этой неделе надо", True, "на этой неделе"),
    ("Нужен пеноплекс 50 мм в Астану до 15 января, доставка", False, "до 15 января"), ("срочно надо 20 листов", False, "срочно"),
    ("нужно 30 пачек", False, "")])
def test_deadline_words(text: str, asked: bool, expected: str) -> None:
    assert _deadline_words(text, asked) == expected


def test_small_helpers() -> None:
    assert _own_gender("Приняла, Айгуль. Она приняла решение.") == "Принял, Айгуль. Она приняла решение."
    assert _without_lead_in("ладно, давайте пол пеноплекс 50, стены вату") == "пол пеноплекс 50, стены вату"
    assert detect_language("пеноплекс алайын") == "kk" and detect_language("нужен пеноплекс") == "ru"
    assert deadline_answer("после праздников", date(2026, 12, 25)) == "planning"


async def test_thickness_is_asked_and_a_bare_number_answers(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс", quantity="20 пачек"),
                   make_output("Принял.", intent="buy")]
    assert "Какая толщина нужна?" in ((await say(c, "Нужен пеноплекс, 20 пачек")).reply or "")
    r = await say(c, "давайте 50")
    assert r.fields["product_details"] == "пеноплекс 50 мм" and "толщина" not in (r.reply or "")


async def test_customer_who_does_not_know_the_thickness_goes_on(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс")] * 3
    await say(c, "Нужен пеноплекс")
    r = await say(c, "не знаю, посоветуйте")
    assert r.fields["product_details"] == "пеноплекс, размер уточнит менеджер"
    assert (await say(c, "20 пачек")).fields["product_details"] == "пеноплекс, размер уточнит менеджер"


async def test_amount_does_not_change_the_thickness(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"),
                   make_output("Принял.", intent="buy", product_details="для фундамента, 30 мм", quantity="30 пачек")]
    await say(c, "Нужен пеноплекс 50 мм")
    assert (await say(c, "мне бы 30 пачек, хватит")).fields["product_details"] == "пеноплекс 50 мм"


async def test_question_the_bot_cannot_answer_does_not_stop_the_dialogue(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"),
                   make_output("Не знаю.", intent="consultation", needs_human=True), make_output("Принял.", intent="buy", quantity="20 пачек")]
    await say(c, "Нужен пеноплекс 50 мм")
    r = await say(c, "А бонусная карта у вас действует?")
    assert r.state == "Collecting" and r.handoff_reason is None and (r.reply or "").startswith("Передал вопрос менеджеру.")
    assert "бонусная карта" in c.notifier.sent[-1] and "не ответил" in c.notifier.sent[-1]
    assert (await say(c, "20 пачек")).fields["quantity"] == "20 пачек"


async def test_question_after_the_request_is_accepted_opens_no_new_one(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="20 пачек",
                               city="Караганда", urgency="this_week")]
    await say(c, "Пеноплекс 50 мм, 20 пачек, Караганда, на этой неделе, 87011234567")
    done = await say(c, "Да")
    r = await say(c, "А кто мне позвонит?")
    assert r.conversation_id == done.conversation_id and "after_done" in r.flags and "кто мне позвонит" in c.notifier.sent[-1]


async def test_plain_answers_need_no_model(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")]
    await say(c, "Нужен пеноплекс 50 мм")
    for text, name, value in (("30 пачек", "quantity", "30 пачек"), ("Караганда", "city", "Караганда"), ("к 1 января", "deadline_text", "к 1 января"),
                              ("87011234567", "phone", "+77011234567")):
        r = await say(c, text)
        assert r.fields[name] == value and "fast_answer" in r.flags, (text, r.flags)
    assert len(llm.calls) == 1 and r.state == "Confirming" and "Срок: к 1 января" in (r.reply or "")


async def test_repeated_question_is_shorter(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")] * 2
    await say(c, "Нужен пеноплекс 50 мм")
    assert "Сколько нужно?" in ((await say(c, "для дачи беру")).reply or "")


async def test_number_without_a_unit_is_asked_about(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"), make_output("Принял.", intent="buy"),
                   make_output("Принял.", intent="buy")]
    await say(c, "Нужен пеноплекс 50 мм")
    r = await say(c, "200")
    assert "200 — это листы или м²?" in (r.reply or "")
    r = await say(c, "листов")
    assert r.fields["quantity"] == "200 листов" and "это листы" not in (r.reply or "")
