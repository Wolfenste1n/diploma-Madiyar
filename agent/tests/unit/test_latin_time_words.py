"""Words about time typed in Latin letters, with typing errors: they reach the card in the customer's words (DIP-54)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from leadagent.core.spelling import readable, time_word
from leadagent.llm.scripted import make_output
from tests.conftest import say
from tests.unit.test_context import Shop, seller, shop  # noqa: F401
from tests.unit.test_hard_dialogues import OK

NEXT_WEEK = ["na sleduyushei nedele", "na sleduyushey nedele", "na sledushei nedele", "na sleduyuschei nedele", "na sleduyushchey nedele",
             "na sleduushei nidele", "na sleduiushei nedele", "Na sleduyushei nedele"]


@pytest.mark.parametrize("typed", NEXT_WEEK)
def test_next_week_in_many_spellings(typed: str) -> None:
    assert readable(typed, latin=True).lower() == "на следующей неделе"


@pytest.mark.parametrize(("typed", "read"), [
    ("zaftra nado", "завтра надо"), ("poslezavtra", "послезавтра"), ("segodnia", "сегодня"), ("v pyatnicu", "в пятницу"), ("k ponedelniku", "к понедельнику"),
    ("do 25 dekabria", "до 25 декабря"), ("v yanvare", "в январе"), ("v fevrale", "в феврале"), ("srochno nado", "срочно надо"),
    ("kelesi aptada", "келесі аптада"), ("kelisi aptada", "келесі аптада"), ("sarsenbige", "сәрсенбіге"), ("erten kerek", "ертең керек")])
def test_other_words_of_time(typed: str, read: str) -> None:
    assert readable(typed, latin=True) == read


@pytest.mark.parametrize("word", ["Марат", "Марта", "Майя", "Аскар", "Караганда", "Сарань", "Абай", "Темиртау", "Шахтинск", "фасад", "крыша", "доставка", "мембрана", "мастика",
                                  "Жанар", "Айдана", "сетка", "праймер", "Серик", "сарай", "дача", "конец", "адрес", "кирпич", "теплица"])
def test_names_towns_and_goods_are_not_words_of_time(word: str) -> None:
    assert time_word(word).lower() == word.lower()


async def test_card_has_the_words_of_the_customer(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="penoplex 50 mm")] + [OK] * 3
    await say(c, "Salem! penoplex 50 mm kerek, 20 list", name=None)
    r = await say(c, "na sledushei nedele")
    assert r.fields["urgency"] == "planning" and r.fields["deadline_text"] == "на следующей неделе"


async def test_misspelt_next_week_in_cyrillic_is_kept_too(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")]
    r = await say(c, "Нужен пеноплекс 50 мм, 20 листов, на следущей неделе", name=None)
    assert r.fields["urgency"] == "planning" and "следущей неделе" in r.fields["deadline_text"]


def test_no_word_of_the_profile_becomes_a_word_of_time() -> None:
    """Towns, products and everyday words of the client file, as they look after the Latin letters are read."""
    profile = Path(__file__).resolve().parents[2] / "profiles" / "technical_insulation" / "qualification.yaml"
    words = {w.lower() for w in re.findall(r"[А-Яа-яЁёӘәҒғҚқҢңӨөҰұҮүҺһІі]{4,}", profile.read_text())}
    changed = {w: time_word(w) for w in words if time_word(w) != w}
    allowed = re.compile(r"недел|апта|месяц|завтра|сегодня|сроч|дүйс|дуйс|сейс|с[әа]рс|бейс|жекс|январ|феврал|март|апрел|ма[йяе]|июн|июл|август|ябр|қаңтар|кантар|кел[еi]с|дей|кей|понед|вторн|сред|четв|пятн|субб|воскр|выходн|ерт|б[үу]г|конц|начал|серед|следу|праздн")
    assert {w: r for w, r in changed.items() if not allowed.search(w)} == {}


@pytest.mark.parametrize("word", ["келеді", "келеди", "келемін", "келетін"])
def test_the_verb_is_not_the_next_week(word: str) -> None:
    assert time_word(word) == word
