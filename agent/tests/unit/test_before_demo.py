"""Defects found on 28 December by 30 new dialogues with the working model (DIP-69)."""

from __future__ import annotations

import pytest

from leadagent.core.card_fields import without_counts_as_sizes
from leadagent.llm.scripted import make_output
from tests.conftest import say
from tests.unit.test_context import Shop, seller, shop  # noqa: F401


@pytest.mark.parametrize(("text", "written", "kept"), [
    ("пеноплекс 50 30 листов", "пеноплекс 50 и 30", "пеноплекс 50"),
    ("пеноплекс 50, 30 листов", "Пеноплекс 50 мм и 30 мм", "Пеноплекс 50 мм"),
    ("пеноплекс 50, 30 листов", "Пеноплекс 50, 30", "Пеноплекс 50"),
    ("пеноплекс 50 и 30, 40 листов", "пеноплекс 50 и 30", "пеноплекс 50 и 30"),
    ("пеноплекс 50 и 30, 30 листов", "пеноплекс 50 и 30 мм", "пеноплекс 50 и 30 мм"),
    ("мембрана 1,5, 3 рулона", "мембрана 1,5", "мембрана 1,5"),
    ("трубка 28 на 13, 13 штук", "трубка 28/13", "трубка 28/13")])
def test_number_of_sheets_without_unit(text: str, written: str, kept: str) -> None:
    assert without_counts_as_sizes(written, [text]) == kept


async def to_summary(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="Пеноплекс 50 мм", quantity="200 листов")] * 9
    for t in ("пеноплекс 50 мм, 200 листов", "Темиртау", "на следующей неделе", "8 701 123 45 67", "Марат"):
        r = await say(c, t)
    assert r.state == "Confirming" and r.fields["deadline_text"] == "на следующей неделе"


async def test_deadline_stays_when_the_amount_is_corrected(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    await to_summary(seller)
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="Пеноплекс 50 мм", quantity="250 листов", urgency="this_week")]
    r = await say(c, "Да, но нужно 250 листов")
    assert r.fields["quantity"] == "250 листов" and r.fields["deadline_text"] == "на следующей неделе"
    assert "на следующей неделе" in r.reply


async def test_unknown_time_does_not_replace_the_amount(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="Пеноплекс 50 мм", quantity="50"),
                   make_output("Понял.", intent="buy", product_category="xps", product_details="Пеноплекс 50 мм", quantity="не знаю когда")]
    await say(c, "пеноплекс 50 мм, 50")
    r = await say(c, "не знаю когда")
    assert r.fields["quantity"].startswith("50") and r.fields["urgency"] == "уточнит менеджер"


@pytest.mark.parametrize(("text", "quantity"), [("не дам номер", "50"), ("потом скажу", "50"), ("листов", "50 листов"), ("м2", "50 м2")])
async def test_last_letter_of_a_word_is_not_metres(seller: Shop, text: str, quantity: str) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="Пеноплекс 50 мм", quantity="50")] * 3
    await say(c, "пеноплекс 50 мм, 50")
    assert (await say(c, text)).fields["quantity"] == quantity


async def test_town_is_not_a_part_of_the_list(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", quantity="20 листов")]
    r = await say(c, "20 листов пеноплекса 100 и 40 листов пеноплекса 50 в Караганду")
    assert r.fields["product_details"] == "20 листов пеноплекса 100; 40 листов пеноплекса 50" and r.fields["city"] == "Караганда"


async def test_lost_preposition(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс на 120 квадратов, толщина 5 см", quantity="120 квадратов")]
    r = await say(c, "нужен пеноплекс на 120 квадратов, толщина 5 см")
    assert " на" not in r.fields["product_details"] and "50 мм" in r.fields["product_details"]


async def test_boards_are_not_sold_in_litres(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="Пеноплекс 50 мм", quantity="30 л")]
    assert (await say(c, "пеноплекс 50мм 30л")).fields["quantity"] == "30 листов"


@pytest.mark.parametrize("text", ["соедините с отделом продаж пожалуйста", "маған адам керек, ботпен сөйлескім келмейді"])
async def test_request_for_a_person(seller: Shop, text: str) -> None:  # noqa: F811
    assert (await say(seller[0], text)).state == "Handoff"


async def test_broken_goods_are_a_complaint(seller: Shop) -> None:  # noqa: F811
    assert (await say(seller[0], "привезли битые листы, что делать?")).state == "Handoff"


async def test_weather_is_not_a_deadline(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Не знаю.", intent="other", needs_human=False)]
    r = await say(c, "Какая погода завтра?")
    assert not r.fields.get("urgency") and not r.fields.get("deadline_text")


def test_town_in_latin_letters(seller: Shop) -> None:  # noqa: F811
    rules = seller[0].rules
    assert rules.city_in("20 sheets, Karaganda") == "Караганда" and rules.city_in("Karaganda or Astana") == ""


async def test_size_of_an_old_mistake_is_not_the_order(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Извините.", intent="other"),
                   make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="15 листов")]
    await say(c, "Вы мне в ноябре вместо 50 привезли 30 мм")
    r = await say(c, "мне ещё 15 листов надо, и чтобы точно 50!")
    assert "30" not in str(r.fields["product_details"]) and r.fields["quantity"] == "15 листов"


async def test_goods_another_man_bought_are_not_the_order(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Понял.", intent="other", product_category="stone_wool", product_details="вату"),
                   make_output("Есть.", intent="availability", product_category="xps", product_details="пеноплекс 100 мм")]
    await say(c, "вчера у вас Сергей вату брал")
    r = await say(c, "пеноплекс 100 есть?")
    assert r.fields["product_category"] == "xps" and "вату" not in r.fields["product_details"]


async def test_question_about_another_product_keeps_the_order(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"),
                   make_output("Есть.", intent="availability", product_category="stone_wool", product_details="вата")]
    await say(c, "нужен пеноплекс 50 мм")
    assert (await say(c, "а вата есть?")).fields["product_category"] == "xps"


async def test_windows_are_not_the_amount(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="stone_wool", product_details="вата 100 мм", quantity="дом 10 на 8, высота стен 3 метра"),
                   make_output("Понял.", intent="buy", product_category="stone_wool", product_details="вата 100 мм", quantity="4 штуки")]
    first = (await say(c, "вата 100 мм, дом 10 на 8, высота стен 3 метра")).fields["quantity"]
    assert first and (await say(c, "окна 4 штуки полтора на полтора и дверь")).fields["quantity"] == first


@pytest.mark.parametrize("words", ["не дам номер", "не знаю когда", "потом скажу"])
async def test_amount_is_not_replaced_by_words(seller: Shop, words: str) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="Пеноплекс 50 мм", quantity="50"),
                   make_output("Понял.", intent="buy", product_category="xps", product_details="Пеноплекс 50 мм", quantity=words)]
    await say(c, "пеноплекс 50 мм, 50")
    assert (await say(c, words)).fields["quantity"] == "50"
