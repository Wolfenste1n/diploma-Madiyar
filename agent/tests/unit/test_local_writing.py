"""How customers in Kazakhstan type: Kazakh without its letters, joined particles, questions without a question mark."""

from __future__ import annotations

import re

import pytest

from leadagent.core.spelling import kazakh_tolerant
from leadagent.core.textutil import looks_like_question
from tests.unit.test_dialogue_fixes import RULES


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
