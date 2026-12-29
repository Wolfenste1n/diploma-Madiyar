"""A separate question to the model finds a request for a person that the word lists miss (DIP-71)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from leadagent.core.person import SHORT, STRICT
from leadagent.core.rules import Rules
from leadagent.llm.base import ChatMessage, LLMResult
from leadagent.llm.scripted import make_output
from tests.conftest import say
from tests.unit.test_context import Shop, seller, shop  # noqa: F401

ROOT_PROFILE = Path(__file__).resolve().parents[2] / "profiles" / "technical_insulation" / "qualification.yaml"

WANTS = "Скажите, а с кем я могу обсудить это устно?"


def model(short: Any, strict: Any, asked: list[str]) -> Any:
    """Answers the two questions about a person as told and every other request like the usual model."""
    def answer(messages: list[ChatMessage]) -> Any:
        system = messages[0].content
        if system in (SHORT, STRICT):
            asked.append("short" if system == SHORT else "strict")
            return short if system == SHORT else strict
        return make_output("Записал.", intent="buy", product_category="xps", product_details="Пеноплекс 50 мм")
    return answer


@pytest.fixture
def asking(seller: Shop) -> Shop:  # noqa: F811
    seller[0].rules.person_question = True
    return seller


async def test_request_the_words_miss(asking: Shop) -> None:
    c, llm = asking
    asked: list[str] = []
    llm.responder = model({"person": True}, {"person": True}, asked)
    r = await say(c, "Пеноплекс 50 мм. " + WANTS)
    assert r.state == "Handoff" and r.handoff_reason == "customer_request" and "person_question" in r.flags
    assert asked == ["short", "strict"] and r.fields["product_details"] == "Пеноплекс 50 мм"


@pytest.mark.parametrize(("short", "strict", "calls"), [
    ({"person": False}, {"person": True}, ["short"]), ({"person": True}, {"person": False}, ["short", "strict"]),
    ("not json", {"person": True}, ["short"]), (LLMResult(error="timeout"), {"person": True}, ["short"])])
async def test_both_answers_must_be_yes(asking: Shop, short: Any, strict: Any, calls: list[str]) -> None:
    c, llm = asking
    asked: list[str] = []
    llm.responder = model(short, strict, asked)
    r = await say(c, "Пеноплекс 50 мм, менеджер мне его советовал")
    assert r.state == "Collecting" and asked == calls


@pytest.mark.parametrize("text", ["Не звоните, лучше пишите сюда", "позовите менеджера"])
async def test_not_asked_when_the_words_are_clear(asking: Shop, text: str) -> None:
    c, llm = asking
    asked: list[str] = []
    llm.responder = model({"person": True}, {"person": True}, asked)
    await say(c, text)
    assert asked == []


async def test_plain_answers_stay_quick(asking: Shop) -> None:
    c, llm = asking
    asked: list[str] = []
    llm.responder = model({"person": False}, {"person": False}, asked)
    await say(c, "пеноплекс 50 мм")
    before = len(llm.calls)
    await say(c, "30 пачек")
    assert len(llm.calls) == before


def test_off_in_the_evaluated_profile() -> None:
    assert not Rules.load(ROOT_PROFILE).person_question
