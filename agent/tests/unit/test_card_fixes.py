"""Amounts, products, cities, languages and answers to questions."""

from __future__ import annotations

import pytest

from leadagent.container import Container
from leadagent.core.rules import NUMBER_WORDS, Rules, amount_in
from leadagent.core.textutil import detect_language, join_thousands, looks_like_question, words_to_digits
from leadagent.llm.scripted import ScriptedLLM, make_output
from tests.conftest import say
from tests.unit.test_dialogue_fixes import RULES, ready, shop  # noqa: F401

Shop = tuple[Container, ScriptedLLM]


@pytest.mark.parametrize(("text", "expected"), [
    ("двести пятьдесят метров", "250 метров"), ("екі жүз метр", "200 метр"), ("две тысячи штук", "2000 штук"),
    ("сто метров", "100 метров"), ("три пять", "3 5"), ("тысяча двести", "1200")])
def test_number_words(text: str, expected: str) -> None:
    assert words_to_digits(text, NUMBER_WORDS) == expected


@pytest.mark.parametrize(("text", "expected"), [
    ("1 200 метров", "1200 метров"), ("10 000 м2", "10000 м2"), ("пеноплекс 50 100 листов", "пеноплекс 50 100 листов"),
    ("8 701 123 45 67", "8 701 123 45 67"), ("1 450 000 тг", "1450000 тг")])
def test_thousands(text: str, expected: str) -> None:
    assert join_thousands(text) == expected


def test_quantity_in() -> None:
    assert RULES.quantity_in("нужно 1 200 метров") == "1200 метров"
    assert RULES.quantity_in("двести пятьдесят метров") == "250 метров"
    assert RULES.quantity_in("размер 3 на 5 метров") == ""
    assert not RULES.grounded("quantity", "800 м2", "нужно 600 м2") and RULES.grounded("quantity", "600 м2", "нужно 600 м2")
    assert amount_in("от 200 до 300 тысяч") == 200_000 and amount_in("100-150 тыс") == 100_000


async def test_large_amount_and_thickness(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="50 мм"),
                   make_output("Принял.", intent="buy", quantity="1200 метров")]
    r = await say(c, "Нужен пеноплекс 50 мм")
    assert not r.fields.get("quantity")
    assert (await say(c, "1 200 метров")).fields["quantity"] == "1200 метров"


async def test_second_product_is_added_not_replaced(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="30 пачек"),
                   make_output("Принял.", intent="buy", product_category="accessories", product_details="клей", quantity="5 банок"),
                   make_output("Принял.", intent="buy", product_details="клей", city="Караганда")]
    await say(c, "Пеноплекс 50 мм, 30 пачек")
    r = await say(c, "И ещё клей, 5 банок")
    assert r.fields["product_details"] == "пеноплекс 50 мм; клей" and r.fields["quantity"] == "30 пачек; 5 банок"
    r = await say(c, "Караганда")
    assert r.fields["product_details"] == "пеноплекс 50 мм; клей" and r.fields["product_category"] == "xps"


async def test_corrected_product_changes_the_category(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="pipe_insulation", product_details="трубки"),
                   make_output("Принял.", intent="buy", product_category="stone_wool", product_details="минвата")]
    await say(c, "Нужны трубки")
    assert (await say(c, "Нет, лучше минвата")).fields["product_category"] == "stone_wool"


async def test_pipes_with_foil_and_a_name_with_lent(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="coated_pipe", product_details="трубки с фольгой")]
    assert (await say(c, "Нужны трубки с фольгой")).fields["product_category"] == "coated_pipe"
    assert "accessories" not in RULES.category_hits("Меня зовут Валентина")


async def test_city_of_delivery_stays(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", city="Астана"),
                   make_output("Принял.", intent="buy", city="Караганда"), make_output("Принял.", intent="buy", city="Караганда")]
    await say(c, "Пеноплекс 50 мм, доставка в Астану")
    assert (await say(c, "Мы сами из Караганды")).fields["city"] == "Астана"
    assert (await say(c, "только не в Караганду")).fields["city"] == "Астана"


async def test_named_amount_is_an_order(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Да.", intent="availability", product_category="xps", product_details="пеноплекс 50 мм",
                               quantity="30 пачек", urgency="this_week")]
    r = await say(c, "Пеноплекс 50 мм есть? Нужно 30 пачек завтра, 87015556677")
    assert r.fields["intent"] == "buy" and r.qualification == "HOT"


async def test_question_before_the_confirmation_is_answered(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await ready(c, llm)
    llm.answers = [make_output("x", intent="buy")] * 2
    r = await say(c, "Сколько стоит доставка?")
    assert "доставки менеджер рассчитает" in (r.reply or "") and r.state == "Confirming"
    r = await say(c, "Вы бот?")
    assert "виртуальный помощник" in (r.reply or "") and "Всё верно?" in (r.reply or "")
    assert "Что нужно" not in (r.reply or "")  # the same card has been shown already
    assert (await say(c, "Да")).state == "Done"


async def test_fixed_answer_is_not_cut_and_can_be_repeated(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")] * 4
    await say(c, "Нужен пеноплекс 50 мм")
    for _ in range(3):
        r = await say(c, "Посчитайте, сколько пачек уйдёт на 100 квадратов?")
        assert "Расчёт количества делает менеджер" in (r.reply or "")


@pytest.mark.parametrize("text", ["Добрый день, доставляете пеноплекс в Астану", "Здравствуйте, есть пеноплекс 50", "с НДС работаете",
                                  "а скидка будет если много"])
def test_question_without_a_mark(text: str) -> None:
    assert looks_like_question(text)


@pytest.mark.parametrize("text", ["Нужна доставка", "Добрый день, нужен пеноплекс", "Караганда"])
def test_not_a_question(text: str) -> None:
    assert not looks_like_question(text)


@pytest.mark.parametrize(("text", "part"), [
    ("Можно по безналичному расчету?", "юридическими лицами"), ("Сколько дней ждать доставку?", "доставки менеджер"),
    ("Где вы находитесь?", "Караганде")])
def test_quick_answer_fits_the_question(text: str, part: str) -> None:
    assert part in RULES.quick_answer(text, "ru")


@pytest.mark.parametrize(("text", "lang"), [("салем пеноплекс багасы канша", "kk"), ("Маган минвата кажет", "kk"), ("XPS 50 мм", "ru"),
                                            ("Logicroof V-RP 1,5", "ru"), ("Hello, how much is XPS?", "en"), ("Какая цена?", "ru")])
def test_language(text: str, lang: str) -> None:
    assert detect_language(text) == lang


def test_ordinary_words_are_not_typos() -> None:
    rules = Rules.from_dict({"typo_words": ["трубка", "крыша", "теплоизоляция", "плотность", "пример", "пеноплекс"]})
    for text in ("труба проходит под полом", "крышка", "тепло", "плотно", "примерно"):
        assert rules.fix_typos(text) == text
    assert rules.fix_typos("пенаплекс") == "пеноплекс"


def test_fractional_size_and_not_needed_product() -> None:
    rules = Rules.from_dict({"price_list": {"strict": True, "ask_patterns": ["цен"], "off_list_patterns": ["трубк"], "groups": [
        {"match": ["мембран"], "unit": "м²", "items": [{"name": "Мембрана 1,2 мм", "size": 1.2, "price": 1},
                                                       {"name": "Мембрана 1,5 мм", "size": 1.5, "price": 2}]}]}})
    answer = rules.price_answer("цена мембраны 1,2 мм", "ru")
    assert "нет" not in answer and "1,5" not in answer
    assert rules.off_list("нужны трубки") and not rules.off_list("мембрана 1,2. Трубки не нужны")


async def test_short_size_and_misspelt_next_week(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="pipe_insulation", quantity="50 м",
                               product_details="труба 22 мм, изоляция 13 мм"),
                   make_output("Принял.", intent="buy", urgency="this_week")]
    assert (await say(c, "ф22/13 нужно 50м")).fields["product_details"] == "ф22/13"
    assert (await say(c, "на следуюшей неделе")).fields["urgency"] == "planning"
