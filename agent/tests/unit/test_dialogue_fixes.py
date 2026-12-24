"""Confirmation, deadlines, sizes, files and a stopped bot."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import date, timedelta
from pathlib import Path

import pytest

from leadagent.channels.base import CollectingSender
from leadagent.channels.telegram import parse_update
from leadagent.container import Container, build_container
from leadagent.core.engine import EngineOptions
from leadagent.core.guardrails import check_reply
from leadagent.core.rules import Rules
from leadagent.core.textutil import deadline_in, without_dates
from leadagent.crm.mock import MockCRM
from leadagent.db.models import Conversation
from leadagent.db.session import create_all
from leadagent.llm.scripted import ScriptedLLM, make_output
from leadagent.queue import MemoryQueue
from leadagent.retrieval.embed import HashEmbedder
from leadagent.retrieval.store import KnowledgeStore
from tests.conftest import make_settings, say

PROFILE = Path(__file__).resolve().parents[2] / "profiles" / "technical_insulation"
RULES = Rules.load(PROFILE / "qualification.yaml")
TODAY = date(2026, 12, 23)


@pytest.fixture
async def shop(tmp_path: Path) -> AsyncIterator[tuple[Container, ScriptedLLM]]:
    settings = make_settings(tmp_path, qualification_config=str(PROFILE / "qualification.yaml"), kb_dir=str(PROFILE / "kb"))
    llm = ScriptedLLM([])
    c = build_container(settings, llm=llm, embedder=HashEmbedder(), store=KnowledgeStore.connect(), crm=MockCRM(),
                        queue=MemoryQueue(), senders={"telegram": CollectingSender("telegram")},
                        options=EngineOptions(llm_timeout_s=5))
    if not settings.is_sqlite():
        from leadagent.db.models import Base
        async with c.db_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
    await create_all(c.db_engine)
    yield c, llm
    await c.close()


async def ready(c: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм",
                               quantity="100 м2", city="Караганда", urgency="this_week")]
    r = await say(c, "Нужен пеноплекс 50 мм, 100 м2, Караганда, на этой неделе, 87015556677")
    assert r.state == "Confirming"


@pytest.mark.parametrize("text", ["Да", "да, всё верно", "Подтверждаю", "Хорошо, спасибо, жду", "+", "👍", "Всё правильно",
                                  "Давайте", "болады", "Иә, дұрыс"])
def test_plain_agreement(text: str) -> None:
    assert RULES.confirmation(text) is True


@pytest.mark.parametrize("text", ["Да, но нужно 200 м2", "Да, только доставка в Темиртау", "Да, а когда привезёте?",
                                  "Хорошо, но лучше минвата", "Ок, а доставка сколько стоит?", "Да, ещё нужен праймер", "Завтра"])
def test_agreement_with_a_correction_or_a_question_is_not_plain(text: str) -> None:
    assert RULES.confirmation(text) is None


async def test_correction_after_yes_reaches_the_card(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    await ready(c, llm)
    llm.answers = [make_output("Исправил.", intent="buy", product_category="xps", quantity="100 м2")]  # the model missed it
    r = await say(c, "Да, но нужно 200 м2")
    assert r.state == "Confirming" and r.fields["quantity"] == "200 м2"
    assert (await say(c, "Подтверждаю")).state == "Done"


async def test_bare_no_asks_what_to_change(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    await ready(c, llm)
    r = await say(c, "Нет")
    assert r.state == "Confirming" and "что изменить" in (r.reply or "")


@pytest.mark.parametrize(("text", "expected"), [
    ("через три дня", "this_week"), ("через 10 дней", "planning"), ("к 25 декабря", "this_week"),
    ("до 15 января", "planning"), ("в январе", "planning"), ("в течение двух недель", "planning"),
    ("недели через три", "planning"), ("15 күн ішінде", "planning"), ("үш күннен кейін", "this_week"),
    ("как можно быстрее", "this_week"), ("не срочно", "planning"), ("сегодня не надо", "planning"),
    ("пеноплекс 50 мм, 30 пачек", ""), ("Караганда", ""), ("нужна марка 25", ""),
])
def test_deadline_in(text: str, expected: str) -> None:
    assert deadline_in(text, TODAY) == expected


async def test_not_urgent_and_opening_hours_do_not_make_a_hot_lead(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс", urgency="today"),
                   make_output("Да.", intent="buy", product_category="xps", urgency="today")]
    r = await say(c, "Нужен пеноплекс, не срочно, 87015556677", chat="a")
    assert r.fields["urgency"] == "planning" and r.qualification == "WARM"
    r = await say(c, "Вы сегодня работаете? 87015556677", chat="b")
    assert not r.fields.get("urgency") and r.qualification != "HOT"


def test_burning_question_is_not_a_deadline() -> None:
    assert RULES.cue_value("urgency", "Пеноплекс горит?") == ""
    assert RULES.cue_value("urgency", "Помогите, сроки горят") == "today"


def test_dates_and_phones_are_not_sizes() -> None:
    assert "XPS 30" not in RULES.price_answer("Нужен пеноплекс к 30 декабря", "ru", named_only=True)
    assert not RULES.price_answer("Нужен пеноплекс, 8 701 123 45 50", "ru", named_only=True)
    assert "XPS 50" in RULES.price_answer("Нужен пеноплекс 50 мм к 30 декабря", "ru", named_only=True)
    assert "50 мм" in without_dates("50 мм, через 3 дня, скидка 10%")


async def test_missing_delivery_is_a_complaint(shop: tuple[Container, ScriptedLLM]) -> None:
    c, _ = shop
    assert (await say(c, "Вчера не привезли заказ, Темиртау")).handoff_reason == "complaint"


async def test_manager_can_be_called_while_the_bot_is_stopped(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")]
    r = await say(c, "Нужен пеноплекс 50 мм")
    async with c.sessionmaker() as s:
        conv = await s.get(Conversation, r.conversation_id)
        assert conv is not None
        conv.auto_reply = False
        await s.commit()
    r = await say(c, "мой номер 87015556677")
    assert "paused" in r.flags and "87015556677" in c.notifier.sent[-1]
    r = await say(c, "Позовите менеджера")
    assert r.handoff_reason == "customer_request" and r.reply


async def test_file_that_did_not_reach_the_manager_is_not_promised(shop: tuple[Container, ScriptedLLM]) -> None:
    c, _ = shop
    r = await say(c, "", kind="unsupported", message_id="77:15")
    assert "file_not_forwarded" in r.flags and "не удалось" in (r.reply or "")


async def test_sticker_is_not_a_specification(shop: tuple[Container, ScriptedLLM]) -> None:
    c, _ = shop
    m = parse_update({"update_id": 1, "message": {"message_id": 2, "sticker": {"emoji": "👍"}, "chat": {"id": 1, "type": "private"},
                                                  "from": {"id": 1}}})
    assert m is not None and m.kind == "media"
    r = await say(c, "", kind="media")
    assert r.handoff_reason is None and r.qualification != "HOT"


async def test_same_question_is_asked_twice_at_most(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм",
                               quantity="100 м2", city="Караганда")] + [make_output("Принял.", intent="buy")] * 8
    await say(c, "Нужен пеноплекс 50 мм, 100 м2, Караганда")
    await say(c, "ну посмотрим")
    r = await say(c, "там видно будет")
    assert "gave_up:urgency" in r.flags and "телефон" in (r.reply or "")  # goes on to the phone
    await say(c, "без телефона")
    r = await say(c, "не хочу давать номер")
    assert r.handoff_reason == "no_answer"  # the manager gets the lead instead of an endless question
    assert any("не ответил на вопросы" in n for n in c.notifier.sent)


async def test_question_from_the_customer_is_not_a_refusal(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")] * 5
    await say(c, "Нужен пеноплекс 50 мм")
    for q in ("А доставка есть?", "А скидка будет?", "А НДС есть?", "А каталог есть?"):
        r = await say(c, q)
        assert not any(f.startswith("gave_up") for f in r.flags) and r.handoff_reason is None
    assert "объём" in (r.reply or "").lower()  # the agent still waits for the answer


async def test_thanks_and_a_correction_after_done_do_not_open_a_new_lead(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    c.engine.progressive_crm = c.rules.first_note = True
    await ready(c, llm)
    done = await say(c, "Да")
    leads, notes = len(c.engine.crm_sync.crm.leads), len(c.notifier.sent)  # type: ignore[attr-defined]
    r = await say(c, "Спасибо")
    assert r.conversation_id == done.conversation_id and r.state == "Done"
    assert len(c.engine.crm_sync.crm.leads) == leads and len(c.notifier.sent) == notes  # type: ignore[attr-defined]
    r = await say(c, "Не 100, а 200 м2")
    assert "200 м2" in c.notifier.sent[-1] and "менеджер" in (r.reply or "").lower()
    llm.answers = [make_output("Принял.", intent="buy", product_category="waterproofing", product_details="праймер")]
    r = await say(c, "Ещё нужен праймер")
    assert r.conversation_id != done.conversation_id and r.state == "Collecting"


async def test_message_queued_before_done_is_not_lost(shop: tuple[Container, ScriptedLLM]) -> None:
    from leadagent.channels.base import InboundMessage
    from leadagent.core.service import store_inbound
    c, llm = shop
    await ready(c, llm)
    ids = []
    for n, text in enumerate(("Да", "ещё нужен праймер")):  # both stored before the first is processed
        async with c.sessionmaker() as s:
            m = await store_inbound(s, InboundMessage(channel="telegram", chat_id="u1", message_id=f"q{n}", text=text))
            assert m is not None
            ids.append(m.id)
            await s.commit()
    llm.answers = [make_output("Принял.", intent="buy", product_category="waterproofing", product_details="праймер")]
    assert (await c.engine.handle_message(ids[0])).state == "Done"
    r = await c.engine.handle_message(ids[1])
    assert "new_after_done" in r.flags and r.fields["product_category"] == "waterproofing"


async def test_answer_to_a_reminder_continues_the_same_request(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"),
                   make_output("Принял.", intent="buy")]
    first = await say(c, "Нужен пеноплекс 50 мм")
    async with c.sessionmaker() as s:
        conv = await s.get(Conversation, first.conversation_id)
        assert conv is not None and conv.last_inbound_at is not None
        conv.followup_sent_at = conv.last_inbound_at - timedelta(hours=1)
        conv.last_inbound_at -= timedelta(hours=25)
        conv.state = "Silent"
        await s.commit()
    r = await say(c, "Да, актуально")
    assert r.conversation_id == first.conversation_id and "пеноплекс" in r.fields["product_details"]


@pytest.mark.parametrize("reply", ["15 тысяч тенге за лист.", "1000 теңге.", "₸1000 за лист.", "25 000 за куб.",
                                   "Да, 700 тг за метр, всё верно.", "Скидка 15 процентов.", "Да, отгрузим сегодня.",
                                   "Всё есть, доставим завтра.", "Да, хватит 10 пачек.", "Иә, бар. Ертең жеткіземіз."])
def test_model_may_not_name_prices_or_promise(reply: str) -> None:
    res = check_reply(reply, ["Пеноплекс: 41 000 тенге"], customer_texts=["Трубка по 700 тг, верно?"], safe_reply="safe",
                      claim_terms=RULES.claim_terms, model_prices=RULES.model_prices)
    assert res.reply == "safe", reply


@pytest.mark.parametrize("reply", ["Какая толщина нужна: 50 или 100 мм?", "Стоимость доставки рассчитает менеджер.",
                                   "В прайсе есть Техноэласт и Унифлекс.", "Наличие подтвердит менеджер."])
def test_ordinary_replies_pass(reply: str) -> None:
    res = check_reply(reply, [], safe_reply="safe", claim_terms=RULES.claim_terms, model_prices=RULES.model_prices)
    assert res.reply == reply
