"""Answers to questions about materials in the example profile (DIP-63). The sentences are written for this file;
the held-out part of the questions was not used."""

from __future__ import annotations

import dataclasses
import re

import pytest
import yaml

from leadagent.core.guardrails import _uses_without_a_source
from leadagent.core.rules import PriceItem, Rules
from leadagent.core.spelling import readable
from leadagent.core.textutil import asks_without_mark, detect_language
from leadagent.llm.scripted import ScriptedLLM, make_output
from tests.conftest import ROOT, say
from tests.unit.test_insulation_profile import b2b  # noqa: F401

PROFILE = ROOT / "profiles" / "technical_insulation" / "qualification.yaml"
RULES = Rules.load(str(PROFILE))
FACTS = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))["replies"]["facts"]


def _numbers(text: str) -> list[str]:
    return sorted(re.findall(r"\d+(?:,\d+)?", text))


@pytest.mark.parametrize("fact", FACTS, ids=[f["ru"][:40] for f in FACTS])
def test_every_answer_has_a_source_and_the_same_numbers_in_both_languages(fact: dict) -> None:  # type: ignore[type-arg]
    assert fact["source"].startswith("https://") and len(fact["source"].split("/")) > 3 and fact["source"].split("/")[3]  # a page, not a home page
    assert _numbers(fact["ru"]) == _numbers(fact["kk"])
    assert max(len(fact["ru"]), len(fact["kk"])) <= 330
    assert not re.search(r"(?i)₸|тенге|теңге|гарантир|кепілдік береміз", fact["ru"] + fact["kk"])


@pytest.mark.parametrize(("text", "part"), [
    ("пеноплекс от шума соседей спасёт?", "не звукоизоляционный"),
    ("в парилку пеноплекс можно ставить?", "В парную не стоит"),
    ("можно ли мембрану пвх стелить на пеноплекс?", "Прямо на плиты нельзя"),
    ("трубы в подвале потеют, что делать?", "K-FLEX"),
    ("чем техноплекс отличается от пеноплекса?", "заводы разные"),
    ("посыпкой вверх или вниз класть эпп?", "Наверх кладут"),
])
def test_exact_question_gets_the_exact_answer(text: str, part: str) -> None:
    assert part in RULES.fact_answer(readable(text), "ru")


@pytest.mark.parametrize("text", [
    "чем утеплить пол, чтобы не гнил?", "мембрана пришла рваная, вернёте деньги?", "пеноплекс 50 есть?", "сколько стоит унифлекс?", "доставка в Темиртау есть?", "нужна минвата 30 пачек"])
def test_other_messages_get_no_material_answer(text: str) -> None:
    assert RULES.fact_answer(readable(text), "ru") == ""


@pytest.mark.parametrize("text", [
    "дом под сайдинг, чем утеплить", "шифер уже лежит, сверху что постелить", "поверх старого рубероида ляжет?", "рубероид салынган устине не тосеуге болады"])
def test_a_material_that_is_already_there_is_not_an_order(text: str) -> None:
    assert not RULES.off_list(text)


@pytest.mark.parametrize("text", [
    "вата су тисе жарамай кала ма", "тобеге кайсысы жаксы болады", "осыны озим жасай аламын ба", "кабырга жылытуга не керек", "арзан гой, сапасы калай"])
def test_kazakh_without_its_letters(text: str) -> None:
    assert detect_language(text) == "kk"


@pytest.mark.parametrize("text", [
    "стена кирпичная, план дома есть", "стакан, ураган, океан", "мен не хватает", "на объекте план поменяли", "Нурлан, Караганда", "мама просила узнать цену"])
def test_russian_stays_russian(text: str) -> None:
    assert detect_language(text) == "ru"


def test_use_of_a_material_needs_a_fragment() -> None:
    kb = ["Пеноплекс Комфорт применяют для утепления балконов и цоколя."]
    assert _uses_without_a_source("Пеноплекс подходит для звукоизоляции.", kb) == ["звукоизоляции"]
    assert _uses_without_a_source("Пеноплекс подходит для утепления балкона.", kb) == []
    assert _uses_without_a_source("Пеноплекс не подходит для звукоизоляции.", kb) == []


async def test_fact_is_said_once_and_the_request_goes_on(b2b: tuple) -> None:  # type: ignore[type-arg]  # noqa: F811
    c, llm, _ = b2b
    assert isinstance(llm, ScriptedLLM)
    llm.answers = [make_output("Да, отлично подходит для звукоизоляции.", intent="consultation")] * 3
    r = await say(c, "Здравствуйте, пеноплекс от шума поможет?")
    assert "не звукоизоляционный" in r.reply, r.flags
    assert "fact" in r.flags and "отлично" not in r.reply
    r = await say(c, "точно пеноплекс от шума не поможет?")
    assert "fact" not in r.flags


async def test_price_question_is_answered_from_the_price_list(b2b: tuple) -> None:  # type: ignore[type-arg]  # noqa: F811
    c, llm, _ = b2b
    llm.answers = [make_output("Принял.", intent="buy")] * 2
    r = await say(c, "сколько стоит пеноплекс, и от шума он поможет?")
    assert "fact" not in r.flags


async def test_question_about_an_order_goes_to_the_manager(b2b: tuple) -> None:  # type: ignore[type-arg]  # noqa: F811
    c, llm, _ = b2b
    llm.answers = [make_output("Спасибо за обращение.", intent="other")] * 2
    r = await say(c, "а кто разгружает машину на объекте?")
    assert "not_a_lead" not in r.flags


@pytest.mark.parametrize(("text", "part"), [
    ("техноэласт или унифлекс на фундамент можно", "Унифлекс ЭПП"), ("скандик или лайт баттс разница в чем", "Назначение у них одно")])
def test_question_without_a_question_mark(text: str, part: str) -> None:
    assert asks_without_mark(text) and part in RULES.fact_answer(readable(text), "ru")


@pytest.mark.parametrize("text", ["Пеноплекс 50 мм, 16 листов на балкон", "Нужен геотекстиль под дренаж, 100 м2", "утепляю лоджию, хочу пеноплекс 20 мм"])
def test_an_order_is_not_a_question(text: str) -> None:
    assert not asks_without_mark(text)


@pytest.mark.parametrize("text", ["я оплатил, чек отправил", "мы оплатили, ждём отгрузку", "привезли плиты, углы побиты"])
def test_payment_and_broken_goods_are_for_a_person(text: str) -> None:
    assert RULES.handoff_reason(readable(text))


@pytest.mark.parametrize("text", ["чем оплатить можно?", "сколько стоит, если оплатить сразу", "привезли бы завтра, сколько будет?"])
def test_question_about_payment_is_not_a_payment(text: str) -> None:
    assert RULES.handoff_reason(readable(text)) is None


def test_another_grade_is_not_offered_as_the_same_one() -> None:
    items = [PriceItem(name=n, unit="м²", price=p, size="", pack="", patterns=[re.compile("биполь")], own=[re.compile("биполь")], category="roll_roofing")
             for n, p in (("Биполь ЭПП", 1300),)]
    rules = dataclasses.replace(RULES, price_list=dataclasses.replace(RULES.price_list, items=items, marks=["экп", "эпп"]))
    assert "«ЭКП» в прайсе нет" in rules.price_answer("почем биполь экп?", "ru")
    assert "в прайсе нет" not in rules.price_answer("почем биполь эпп?", "ru")
