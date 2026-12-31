"""The customer who does not know the material, answers "да" to an open question or wants to read the price list first (DIP-73)."""

from __future__ import annotations

import time

import pytest

from leadagent.core.phrases import _FILLER_RE
from leadagent.llm.scripted import make_output
from tests.conftest import say
from tests.unit.test_context import Shop, seller, shop  # noqa: F401

HELP = "Подскажу. Что делаем: крышу, стены, пол или фундамент?"
HELP_KK = "Көмектесемін. Не істейміз: шатыр ма, қабырға ма?"
WAITS = "Хорошо. Когда определитесь, напишите."


@pytest.fixture
def helper(seller: Shop) -> Shop:  # noqa: F811
    c, llm = seller
    c.rules.messages |= {"help_choose": HELP, "help_choose_kk": HELP_KK, "take_your_time": WAITS}
    llm.answers = [make_output("Записал.", intent="other")] * 12
    return seller


async def greeted(helper: Shop, text: str = "Привет") -> str:
    return (await say(helper[0], text)).reply


@pytest.mark.parametrize("text", ["Не знаю", "хз", "без понятия", "не помню как называется", "ne znayu", "hz", "ну не знаю даже", "не в курсе", "да я сам не знаю"])
async def test_help_instead_of_the_same_question(helper: Shop, text: str) -> None:
    await greeted(helper)
    r = await say(helper[0], text)
    assert r.reply == HELP and r.state == "Collecting"
    assert not r.fields.get("product_category") and not r.handoff_reason


@pytest.mark.parametrize("text", ["білмеймін", "білмей тұрмын", "билмеймин", "bilmeimin"])
async def test_help_in_kazakh(helper: Shop, text: str) -> None:
    await greeted(helper, "Сәлеметсіз бе")
    assert (await say(helper[0], text)).reply == HELP_KK


async def test_help_is_sent_once_then_the_manager(helper: Shop) -> None:
    c, _ = helper
    await greeted(helper)
    replies = [await say(c, "не знаю") for _ in range(3)]
    assert replies[0].reply == HELP
    assert HELP not in replies[1].reply and "своими словами" in replies[1].reply and "?" in replies[1].reply
    assert replies[2].handoff_reason == "no_answer"


async def test_an_answer_to_the_help_is_not_a_refusal(helper: Shop) -> None:
    c, llm = helper
    llm.answers = [make_output("Принял.", intent="buy")] * 4
    await greeted(helper)
    for text in ("не знаю", "сарай", "20 квадратов"):
        r = await say(c, text)
    assert not r.handoff_reason and r.state == "Collecting"


async def test_where_it_goes_is_enough_to_go_on(helper: Shop) -> None:
    c, llm = helper
    await greeted(helper)
    await say(c, "не знаю")
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps")]
    r = await say(c, "пеноплекс на фундамент")
    assert r.fields["product_category"] == "xps" and "толщина" in r.reply


@pytest.mark.parametrize("text", ["да", "ага", "ну", "ок"])
async def test_empty_answer_is_not_written_down(helper: Shop, text: str) -> None:
    c, _ = helper
    c.rules.questions_again["ru"]["product_category"] = "Какой материал вас интересует?"
    await greeted(helper)
    r = await say(c, text)
    assert "аписал" not in r.reply and "ринял" not in r.reply and "спасибо" not in r.reply.lower()
    assert c.rules.question("product_category", "ru") in r.reply
    assert (await say(c, text)).reply != r.reply


@pytest.mark.parametrize("text", ["посмотрю КП и напишу", "изучу прайс, потом напишу", "подумаю", "нет", "пока просто смотрю", "пока изучаю", "не нужно ничего", "ничего"])
async def test_customer_who_is_not_ready_is_not_asked_again(helper: Shop, text: str) -> None:
    await greeted(helper)
    r = await say(helper[0], text)
    assert r.reply == WAITS and r.state == "Collecting"


@pytest.mark.parametrize("text", ["не знаю, пеноплекс наверное", "не знаю, 20 листов чего-нибудь", "да, пеноплекс", "ок, 8 701 123 45 67"])
async def test_an_answer_with_data_goes_the_usual_way(helper: Shop, text: str) -> None:
    await greeted(helper)
    r = await say(helper[0], text)
    assert r.reply not in (HELP, WAITS)


async def test_without_the_text_in_the_profile_nothing_changes(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    c.rules.messages = {k: v for k, v in c.rules.messages.items() if not k.startswith(("help_choose", "take_your_time"))}
    llm.answers = [make_output("Записал.", intent="buy")] * 3
    await say(c, "Привет")
    r = await say(c, "не знаю")
    assert r.state == "Collecting" and c.rules.question("product_category", "ru") in r.reply


async def test_unknown_deadline_is_left_to_the_manager(helper: Shop) -> None:
    c, llm = helper
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="Пеноплекс 50 мм", quantity="200 листов")] * 4
    await say(c, "пеноплекс 50 мм, 200 листов")
    asked = await say(c, "Темиртау")
    assert c.rules.question("urgency", "ru") in asked.reply
    r = await say(c, "не знаю")
    assert r.fields["urgency"] == "уточнит менеджер" and c.rules.question("phone", "ru") in r.reply


def test_long_mumbling_is_read_at_once() -> None:
    started = time.perf_counter()
    assert not _FILLER_RE.fullmatch("м" * 3000 + "!" * 3000 + "x") and _FILLER_RE.fullmatch("ну ммм, да...")
    assert time.perf_counter() - started < 1
