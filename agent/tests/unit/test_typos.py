from __future__ import annotations

import re
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from leadagent.channels.base import CollectingSender
from leadagent.container import Container, build_container
from leadagent.core.engine import EngineOptions
from leadagent.core.rules import Rules, _edit_distance, _nearest_word
from leadagent.core.textutil import looks_like_question
from leadagent.crm.mock import MockCRM
from leadagent.db.session import create_all
from leadagent.llm.scripted import ScriptedLLM, make_output
from leadagent.queue import MemoryQueue
from leadagent.retrieval.embed import HashEmbedder
from leadagent.retrieval.store import KnowledgeStore
from tests.conftest import make_settings, say

ROOT = Path(__file__).resolve().parents[2]
PROFILE = ROOT / "profiles" / "technical_insulation"
VOCAB = sorted(["пеноплекс", "пенополистирол", "техноэласт", "мембрана", "мембраны", "фундамент", "кровля", "кровли"])


def test_edit_distance() -> None:
    assert _edit_distance("пенаплекс", "пеноплекс") == 1
    assert _edit_distance("техноэлст", "техноэласт") == 1
    assert _edit_distance("кровля", "кролвя") == 1  # two letters swapped


def test_nearest_word_typo_and_cut_word() -> None:
    assert _nearest_word("пенаплекс", VOCAB) == "пеноплекс"
    assert _nearest_word("фундамет", VOCAB) == "фундамент"
    assert _nearest_word("мембр", VOCAB) == "мембрана"     # cut short, one stem
    assert _nearest_word("пено", VOCAB) == ""              # пеноплекс or пенополистирол: not sure
    assert _nearest_word("кровать", VOCAB) == ""           # an ordinary word stays
    assert _nearest_word("привет", VOCAB) == ""


def test_fix_typos_keeps_other_words() -> None:
    rules = Rules.load(ROOT / "profiles" / "technical_insulation" / "qualification.yaml")
    rules.typo_vocab = VOCAB
    assert rules.fix_typos("Скока стоит пенаплекс 50?") == "Скока стоит пеноплекс 50?"
    assert rules.fix_typos("нужна мембр на кравлю") == "нужна мембрана на кравлю"
    assert rules.fix_typos("Добрый день") == "Добрый день"


def test_off_list_answer_first_match() -> None:
    rules = Rules.load(ROOT / "profiles" / "technical_insulation" / "qualification.yaml")
    rules.off_list_info = [([re.compile("трубк.*улиц", re.I)], {"ru": "для улицы AG"}),
                           ([re.compile("трубк", re.I)], {"ru": "трубки ST", "kk": "ST түтіктері"})]
    assert rules.off_list_answer("трубки на улицу", "ru") == "для улицы AG"
    assert rules.off_list_answer("трубки 22", "kk") == "ST түтіктері"
    assert rules.off_list_answer("пеноплекс", "ru") == ""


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


async def test_misspelt_product_gets_its_price(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    llm.answers = [make_output("Уточню у менеджера.", intent="price", product_category="xps",
                               product_details="Пеноплекс 50 мм")]
    r = await say(c, "сколько стоит пенаплекс 50 мм?")
    assert "XPS 50 мм" in (r.reply or "")
    assert "еноплекс" in str(r.fields["product_details"])  # the corrected word counts as the customer's own


async def test_next_week_is_not_this_week(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", urgency="this_week")]
    r = await say(c, "Нужен пеноплекс на следующей неделе")
    assert r.fields["urgency"] == "planning" and "urgency_next_week" in r.flags


async def test_question_does_not_turn_a_purchase_into_advice(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    llm.answers = [
        make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"),
        make_output("Менеджер подскажет.", intent="consultation", product_category="xps"),
    ]
    await say(c, "Нужен пеноплекс 50 мм")
    r = await say(c, "А чем он отличается от пенопласта?")
    assert r.fields["intent"] == "buy" and "intent_kept" in r.flags


async def test_product_outside_the_price_list_gets_facts_then_the_manager(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    c.rules.price_list = Rules.from_dict({"price_list": {
        "strict": True, "off_list_patterns": ["трубк"],
        "groups": [{"match": ["пеноплекс"], "unit": "м³", "items": [{"name": "XPS 50", "price": 1}]}]}}).price_list
    c.rules.off_list_info = [([re.compile("трубк", re.I)], {"ru": "Трубки из каучука подходят для отопления."})]
    # The model asks for a person at once: the facts are said all the same.
    llm.answers = [make_output("Да, есть.", intent="buy", product_category="pipe_insulation", needs_human=True)]
    r = await say(c, "Нужны трубки для отопления")
    assert r.handoff_reason == "off_list" and "off_list_info" in r.flags
    assert (r.reply or "").startswith("Трубки из каучука подходят для отопления.")


def test_question_without_a_question_mark() -> None:
    assert looks_like_question("чем клеить пеноплекс к бетону")
    assert looks_like_question("чем лучше утеплить стену")
    assert not looks_like_question("чем быстрее, тем лучше")
    assert not looks_like_question("пеноплекс 50 мм, 30 пачек")


async def test_size_in_a_separate_message_is_kept(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="pipe_insulation", product_details="трубка"),
                   make_output("Принял.", intent="buy", product_category="pipe_insulation", product_details="трубка")]
    await say(c, "Нужна трубка для отопления")
    r = await say(c, "Наружный диаметр 32, изоляция 13 мм")
    assert r.fields["product_details"] == "трубка, Наружный диаметр 32, 13 мм"


async def test_deadline_in_days_and_next_week_stay(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"),
                   make_output("Принял.", intent="buy", product_category="xps"),
                   make_output("Принял.", intent="buy", product_category="xps", urgency="this_week"),
                   make_output("Принял.", intent="buy", product_category="xps", urgency="this_week")]
    await say(c, "Нужен пеноплекс 50 мм")
    assert (await say(c, "через три дня")).fields["urgency"] == "this_week"
    assert (await say(c, "хотя лучше на следующей неделе")).fields["urgency"] == "planning"
    assert (await say(c, "30 пачек")).fields["urgency"] == "planning"  # not changed back on the next turn


async def test_plain_answer_does_not_call_the_manager(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"),
                   make_output("Принял.", intent="buy", product_category="xps", city="Сарань", needs_human=True),
                   make_output("Уточню.", intent="buy", product_category="xps", needs_human=True)]
    await say(c, "Нужен пеноплекс 50 мм")
    r = await say(c, "Шахтинск, хотя нет, Сарань")
    assert r.handoff_reason is None and "needs_human_ignored" in r.flags
    r = await say(c, "А кто у вас отвечает за монтаж на объекте?")
    assert r.handoff_reason == "model_needs_human"


def test_thickness_is_not_density() -> None:
    rules = Rules.from_dict({"price_list": {"ask_patterns": ["цен"], "groups": [{"match": ["минплит"], "unit": "м³", "items": [
        {"name": "Вата А (плотность 50)", "size": 50, "price": 1}, {"name": "Вата Б (плотность 100)", "size": 100, "price": 2}]}]}})
    thick = rules.price_answer("минплита 100 мм цена", "ru")
    assert "Вата А" in thick and "Вата Б" in thick and "Толщину плиты подтвердит менеджер" in thick
    dense = rules.price_answer("минплита плотность 100 цена", "ru")
    assert "Вата А" not in dense and "Вата Б" in dense


async def test_product_to_order_is_collected_like_a_lead(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    base = Rules.from_dict({
        "notifications": {"first_note": True},
        "price_list": {"strict": True, "off_list_patterns": ["\\bосп\\b"], "off_list_info": [
            {"patterns": ["\\bосп\\b"], "order": True, "ru": "По ОСП уточнит менеджер."}],
            "groups": [{"match": ["пеноплекс"], "unit": "м³", "items": [{"name": "XPS 50", "price": 1}]}]}})
    c.rules.price_list, c.rules.off_list_info, c.rules.to_order = base.price_list, base.off_list_info, base.to_order
    c.rules.first_note = c.engine.progressive_crm = True
    llm.answers = [make_output("Нет.", intent="buy", product_details="ОСП 12 мм", quantity="40 листов", needs_human=True),
                   make_output("Принял.", city="Караганда")]
    r = await say(c, "Нужны ОСП 12 мм, 40 листов")
    assert r.handoff_reason is None and (r.reply or "").startswith("По ОСП уточнит менеджер.") and "?" in (r.reply or "")
    assert r.fields["quantity"] == "40 листов" and r.qualification == "WARM"
    assert [n for n in c.notifier.sent if n.startswith("Новый клиент пишет")]
    r = await say(c, "Караганда")
    assert r.fields["city"] == "Караганда" and r.handoff_reason is None
    assert len([n for n in c.notifier.sent if n.startswith("Новый клиент пишет")]) == 1


async def test_crm_and_manager_follow_the_dialogue(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    c.rules.first_note = c.engine.progressive_crm = True
    synced: list[tuple[str | None, bool]] = []
    real = c.engine.crm_sync.sync

    async def spy(lead_id, reason=None, notify=True):  # type: ignore[no-untyped-def]
        synced.append((reason, notify))
        return await real(lead_id, reason=reason, notify=notify)

    c.engine.crm_sync.sync = spy  # type: ignore[method-assign]
    llm.answers = [make_output("Здравствуйте!", intent="other"),
                   make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"),
                   make_output("Да, утеплитель плотный.", intent="buy", product_category="xps"),
                   make_output("Принял.", intent="buy", product_category="xps", phone="87015556677")]
    await say(c, "Добрый день")
    assert not synced  # a greeting alone is not a lead
    await say(c, "Нужен пеноплекс 50 мм")
    await say(c, "А он плотный?")
    await say(c, "87015556677")
    assert synced == [("started", True), (None, False), ("updated", True)]
    assert any(n.startswith("Заявка обновилась") and "+77015556677" in n for n in c.notifier.sent)


async def test_crm_is_not_touched_after_the_manager_answers(shop: tuple[Container, ScriptedLLM]) -> None:
    c, llm = shop
    c.engine.progressive_crm = True
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")]
    r = await say(c, "Нужен пеноплекс 50 мм")
    assert r.conversation_id is not None
    calls = c.engine.crm_sync.crm.calls  # type: ignore[attr-defined]
    assert calls >= 1
    await c.engine.manager_reply(r.conversation_id, "Здравствуйте, это менеджер. Сколько нужно?")
    calls = c.engine.crm_sync.crm.calls  # type: ignore[attr-defined]
    await say(c, "30 пачек, мой номер 87015556677")
    assert c.engine.crm_sync.crm.calls == calls  # type: ignore[attr-defined]
