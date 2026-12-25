"""How customers in Kazakhstan type: Kazakh without its letters, joined particles, questions without a question mark."""

from __future__ import annotations

import re

import pytest

from leadagent.core.spelling import kazakh_tolerant, readable
from leadagent.core.textutil import deadline_in, looks_like_question, slang_sizes, without_refused_delivery
from leadagent.llm.scripted import make_output
from tests.conftest import say
from tests.unit.test_context import Shop, seller, shop  # noqa: F401
from tests.unit.test_dialogue_fixes import RULES, TODAY
from tests.unit.test_hard_dialogues import OK, order


@pytest.mark.parametrize(("pattern", "text"), [
    ("қанша\\s+тұр", "канша турады"), ("бағас", "багасы"), ("[қк]ымбат", "кымбат"), ("жеткіз", "жеткизесиздер ме"), ("жеткіз", "жеткызу"), ("өтінім\\w*", "отиним")])
def test_patterns_find_words_without_kazakh_letters(pattern: str, text: str) -> None:
    assert re.search(kazakh_tolerant(pattern), text) and kazakh_tolerant("цена\\s+лист") == "цена\\s+лист"


@pytest.mark.parametrize("text", ["канша турады", "барма", "керекпе менеджер", "калай аламыз", "жеткизу болама"])
def test_kazakh_question_without_a_question_mark(text: str) -> None:
    assert looks_like_question(text)


@pytest.mark.parametrize("text", ["ия дурыс", "жаксы", "макул", "бари дурыс", "иә, жарайды", "жақсы, күтемін", "жаксы кутемин"])
def test_yes_without_kazakh_letters(text: str) -> None:
    assert RULES.confirmation(text) is True


def test_no_is_still_no() -> None:
    assert RULES.confirmation("жок, дурыс емес") is not True and RULES.confirmation("жоқ") is not True


@pytest.mark.parametrize(("typed", "read"), [("роклайт сто миллиметров", "роклайт 100 мм"), ("қалыңдығы елу миллиметр ғой", "қалыңдығы 50 мм ғой"),
                                             ("отыз миллиметр", "30 мм"), ("50 миллиметров", "50 мм"), ("сорок пачек", "сорок пачек")])
def test_sizes_in_words(typed: str, read: str) -> None:
    assert readable(typed) == read


def test_slang_and_amount_after_the_unit() -> None:
    assert slang_sizes("пеноплекс тридцатка") == "пеноплекс 30 мм" and slang_sizes("полтос") == "50 мм"
    assert RULES.quantity_in("листов 70") == "70 листов" and RULES.quantity_in("где то пачек сорок") == "40 пачек"
    assert RULES.quantity_in("он екі пачка") == "12 пачка" and RULES.quantity_in("20 листов по 50 мм") == "20 листов"
    assert deadline_in("к маю управиться хочу", TODAY) == "planning"


def test_refused_delivery() -> None:
    assert without_refused_delivery("доставка не нужна, сам приеду")[1] and without_refused_delivery("жеткізудің керегі жоқ, өзім аламын")[1]
    assert not without_refused_delivery("доставка в Темиртау нужна")[1]


@pytest.mark.parametrize("text", ["да, Караганда, всё верно", "да, двадцать листов", "Да, и сертификат приложите к предложению"])
async def test_yes_that_repeats_the_card_confirms(seller: Shop, text: str) -> None:  # noqa: F811
    c, llm = seller
    await order(c, llm)
    r = await say(c, text)
    assert r.state == "Done" and ("сертификат" in r.fields.get("wishes", "")) == ("сертификат" in text)


@pytest.mark.parametrize("text", ["да, но Темиртау", "да, 30 листов", "да, только 25 листов"])
async def test_yes_with_another_value_does_not_confirm(seller: Shop, text: str) -> None:  # noqa: F811
    c, llm = seller
    await order(c, llm)
    assert (await say(c, text)).state == "Confirming"


async def test_order_written_in_lines(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy")] * 3
    r = await say(c, "Нужны цены по каждой позиции:\nпеноплекс 100 мм - 85 листов\nгеотекстиль 200 - 7 рулонов\nскотч - 14 шт")
    assert r.fields["product_details"] == "пеноплекс 100 мм - 85 листов; геотекстиль 200 - 7 рулонов; скотч - 14 шт" and r.fields["quantity"].startswith("85 листов; 7 рулонов")


async def test_second_product_keeps_the_first_amount(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    await order(c, llm)
    llm.answers = [make_output("Принял.", intent="buy", product_details="пеноплекс 50 мм; клей-пена", quantity="8 баллонов")] * 2
    r = await say(c, "и ещё клей-пену к нему, 8 баллонов")
    assert "20 листов" in r.fields["quantity"] and "8 баллонов" in r.fields["quantity"]


async def test_size_said_later_and_the_way_to_get_the_goods(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="waterproofing", product_details="геотекстиль", quantity="6 рулонов"), OK, OK]
    await say(c, "Нужен геотекстиль, 6 рулонов")
    assert "200 г" in (await say(c, "200 г/м2 плотность")).fields["product_details"]
    assert (await say(c, "доставка не нужна, сам заберу")).fields["fulfilment"] == "pickup"


@pytest.mark.parametrize(("typed", "read"), [("бир жарым куб", "1,5 куб"), ("полтора куба", "1,5 куба"), ("Aстана", "Астана"), ("тoлщина 60 мм, 50 лиcт", "толщина 60 мм, 50 лист"),
                                             ("salem, маған Carbon ECO керек", "салем, маған Carbon ECO керек"), ("bir aidan keiin", "бір айдан кейін"), ("kuwti", "kuwti")])
def test_halves_lookalikes_and_mixed_messages(typed: str, read: str) -> None:
    assert readable(typed, keep={"carbon", "eco"}) == read


async def test_only_the_size_is_corrected(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    await order(c, llm)
    r = await say(c, "80 мм екен")
    assert r.fields["product_details"] == "пеноплекс 80 мм" and r.fields["quantity"] == "20 листов"


async def test_nothing_more_is_needed_does_not_cancel(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    c.rules.messages |= {"cancelled": "Заявку закрыл."}
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"), OK]
    await say(c, "Нужен пеноплекс 50 мм")
    assert (await say(c, "жоқ, артық ештеңе керек емес")).state == "Collecting"


async def test_address_word_is_not_a_name_and_the_name_next_to_the_phone_wins(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    c.rules.ask_name = True
    llm.answers = [make_output("Принял.", intent="buy", name="Аға"), make_output("Принял.", intent="buy", name="Техник"), OK]
    assert not (await say(c, "Аға, пеноплекс бар ма")).fields.get("name")
    assert (await say(c, "8 700 130 03 30 Мұрат")).fields["name"] == "Мұрат"
