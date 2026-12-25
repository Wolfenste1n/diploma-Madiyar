"""Ready answers under a question: buttons in Telegram, plain text everywhere else."""

from __future__ import annotations

import json

import httpx
import pytest
import respx

from leadagent.channels.base import OutboundMessage
from leadagent.channels.telegram import TelegramClient, TelegramSender
from leadagent.core.rules import _choices
from leadagent.llm.scripted import make_output
from tests.conftest import say
from tests.unit.test_context import Shop, seller, shop  # noqa: F401


@pytest.fixture
def offers(seller: Shop) -> Shop:  # noqa: F811
    r = seller[0].rules
    r.buttons = {"confirm": {"ru": ["Да, всё верно", "Исправить"], "kk": ["Иә, бәрі дұрыс", "Түзету"]}, "unit": _choices(["листов", "м²"]),
                 "urgency": _choices(["На этой неделе", "Не срочно"])}
    r.size_buttons = {"xps": _choices(["30 мм", "50 мм", "Не знаю"]), "roll_roofing": _choices(["ЭПП, нижний", "ЭКП, верхний"])}
    return seller


async def test_buttons_follow_the_question(offers: Shop) -> None:
    c, llm = offers
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс")] + [make_output("Принял.", intent="buy")] * 7
    assert (await say(c, "Нужен пеноплекс")).choices == ["30 мм", "50 мм", "Не знаю"]
    r = await say(c, "50 мм")
    assert "50 мм" in r.fields["product_details"] and r.choices == []  # the amount is written, not chosen
    assert (await say(c, "200")).choices == ["листов", "м²"]
    assert (await say(c, "листов")).fields["quantity"] == "200 листов"
    assert (await say(c, "Караганда")).choices == ["На этой неделе", "Не срочно"]
    r = await say(c, "Не срочно")
    assert r.fields["urgency"] == "planning" and r.choices == []
    r = await say(c, "87011234567")
    assert r.state == "Confirming" and r.choices == ["Да, всё верно", "Исправить"]
    r = await say(c, "Исправить")
    assert "Напишите, что изменить" in (r.reply or "") and r.choices == [] and r.state == "Confirming"
    assert (await say(c, "Да, всё верно")).state == "Done"


async def test_layer_chosen_with_a_button_stays_in_the_card(offers: Shop) -> None:
    c, llm = offers
    c.rules.details_need["roll_roofing"] = {"pattern": "экп|эпп|оба", "ru": "Какой слой нужен?"}
    c.rules.categories.setdefault("roll_roofing", "Рулонные")
    c.rules.category_keywords["roll_roofing"] = ["техноэласт"]
    llm.answers = [make_output("Принял.", intent="buy", product_category="roll_roofing", product_details="Техноэласт")] * 2
    assert (await say(c, "Нужен техноэласт")).choices == ["ЭПП, нижний", "ЭКП, верхний"]
    r = await say(c, "ЭКП, верхний")
    assert r.fields["product_details"] == "Техноэласт, ЭКП, верхний" and "Какой слой" not in (r.reply or "")


async def test_no_buttons_without_the_setting(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс")]
    assert (await say(c, "Нужен пеноплекс")).choices == []


@respx.mock
async def test_telegram_keyboard() -> None:
    route = respx.post(url__regex=r".*/sendMessage").mock(return_value=httpx.Response(200, json={"ok": True, "result": {"message_id": 5}}))
    sender = TelegramSender(TelegramClient("token"))
    await sender.send(OutboundMessage(chat_id="1", text="Когда?", choices=["На этой неделе", "На следующей неделе", "Не срочно"]))
    await sender.send(OutboundMessage(chat_id="1", text="Номер?", ask_phone=True, choices=["лишнее"]))
    await sender.send(OutboundMessage(chat_id="1", text="Спасибо"))
    marks = [json.loads(call.request.content)["reply_markup"] for call in route.calls]
    assert [[b["text"] for b in row] for row in marks[0]["keyboard"]] == [["На этой неделе", "На следующей неделе"], ["Не срочно"]]
    assert marks[0]["one_time_keyboard"] and marks[1]["keyboard"][0][0]["request_contact"] and marks[2] == {"remove_keyboard": True}
