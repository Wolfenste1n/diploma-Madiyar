"""How customers in Kazakhstan type: Kazakh without its letters, joined particles, questions without a question mark."""

from __future__ import annotations

import re

import pytest

from leadagent.core.spelling import as_written, kazakh_tolerant, readable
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


def test_brands_and_names_in_latin_letters() -> None:
    assert readable("tehnoelast EPP 4mm bar ma") == "техноэласт эпп 4мм бар ма"
    assert as_written("Даулет", ["8 701 123 45 67 Daulet"]) == "Daulet" and as_written("Асхат", ["меня зовут Асхат"]) == "Асхат"
    assert readable("ДД! почём экструзия") == "Добрый день! почём экструзия" and slang_sizes("экструзия 40ка") == "экструзия 40 мм"
    assert deadline_in("бір аптадан кейін", TODAY) == "planning" and without_refused_delivery("машину свою отправим")[1]


async def test_cancel_after_the_request_is_accepted(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    c.rules.messages |= {"cancelled": "Заявку закрыл."}
    await order(c, llm)
    assert (await say(c, "да")).state == "Done"
    r = await say(c, "Отменяйте, брат уже привёз")
    assert r.qualification == "COLD" and r.reply == "Заявку закрыл." and any("отказался" in n for n in c.notifier.sent)


async def test_easy_money_gets_no_questions_about_materials(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    c.rules.spam_patterns = [re.compile("(?i)заработок")]
    c.rules.messages |= {"not_a_lead": "Спасибо, сообщение получили."}
    r = await say(c, "Заработок 30 000 тг в день, пиши +")
    assert r.reply == "Спасибо, сообщение получили." and not r.fields.get("product_category") and not llm.calls


async def test_phone_and_story_stay_out_of_the_product(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс")] + [OK] * 3
    await say(c, "Нужен пеноплекс")
    r = await say(c, "8-700-100-20-30 Гульмира")
    assert r.fields["product_details"] == "пеноплекс" and r.fields["phone"] == "+77001002030"


async def test_question_about_a_named_product_is_an_interest(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Уточню.", intent="other")]
    assert (await say(c, "На пеноплекс паспорт качества бар ма")).fields.get("intent") == "availability"


async def test_weight_of_a_bucket_is_not_the_amount(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Жақсы.", intent="buy", product_category="waterproofing", product_details="мастика", quantity="5 шелек"), make_output("Жақсы.", intent="buy", quantity="20 кг")]
    await say(c, "мастика керек 5 шелек")
    r = await say(c, "20 кг болса")
    assert r.fields["quantity"] == "5 шелек" and "20 кг" in r.fields["product_details"]


def test_more_ways_to_agree() -> None:
    assert all(RULES.confirmation(x) is True for x in ("теперь верно", "Барлығы дұрыс", "ия солай", "иә, соны")) and readable("калындыгы жуз миллиметр").endswith("100 мм")


async def test_metres_are_not_square_metres(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"), make_output("Принял.", intent="buy", quantity="20 м²")]
    await say(c, "Нужен пеноплекс 50 мм")
    assert "метр" in (await say(c, "метров 20")).fields["quantity"]


def test_latin_kazakh_about_money_and_a_person_is_read() -> None:
    assert readable("menedjer bar ma? adammen soileseiin").startswith("менеджер бар ма? адаммен") and "табыс" in readable("Kunine 30 000 tg tabys!")


def test_town_outside_the_list_in_kazakh_letters() -> None:
    assert RULES.grounded("city", "Каскелен", "қаскелеңге, доставкамен") and not RULES.grounded("city", "Астана", "қаскелеңге, доставкамен")
