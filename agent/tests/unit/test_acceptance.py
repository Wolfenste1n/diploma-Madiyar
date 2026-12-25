"""Acceptance checks of docs/16: every part of the expected result of the test cases named here."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from sqlalchemy import func, select

from leadagent.container import Container, build_container
from leadagent.core.lead_schema import OutputError, parse_model_output
from leadagent.core.prompt import PROMPT_VERSION
from leadagent.crm.mock import MockCRM
from leadagent.db.models import Contact, Conversation, CrmSync, Lead, LlmTrace
from leadagent.llm.scripted import ScriptedLLM, make_output
from leadagent.queue import MemoryQueue
from leadagent.retrieval.embed import HashEmbedder
from leadagent.retrieval.ingest import ingest
from leadagent.retrieval.store import KnowledgeStore
from leadagent.timeutil import utcnow
from tests.conftest import say, sent

CATS = ["radiators", "boilers", "mixers"]


async def test_tc03_dialogue_continues_after_a_restart(container: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Какой город?", intent="buy", product_category="radiators", product_details="радиатор 10 секций")]
    first = await say(container, "Нужен радиатор 10 секций")
    # A new process: nothing is shared with the old one but the database.
    fresh = build_container(container.settings, llm=ScriptedLLM([make_output("Принял.", intent="buy", city="Астана")]),
                            embedder=HashEmbedder(), store=container.store, crm=MockCRM(), queue=MemoryQueue(),
                            senders=container.senders)
    try:
        second = await say(fresh, "Астана")
    finally:
        await fresh.db_engine.dispose()
    assert second.conversation_id == first.conversation_id and second.state == "Collecting"
    assert second.fields == {**first.fields, "city": "Астана"}


async def test_tc25_rules_changed_in_the_file_work_after_a_restart(container: Container, llm: ScriptedLLM, tmp_path: Path) -> None:
    llm.answers = [make_output("Принял.", intent="buy", product_category="radiators", product_details="радиатор 10 секций", quantity="2 шт", city="Астана",
                               fulfilment="delivery", urgency="this_week")]
    order = "Радиатор 10 секций, 2 штуки, доставка в Астану на этой неделе, 87011234567"
    assert (await say(container, order)).qualification == "HOT"
    text = Path(container.settings.qualification_config).read_text(encoding="utf-8")
    data = yaml.safe_load(text)
    data["classification"] = [r for r in data["classification"] if r["class"] != "HOT"]
    data["fallback_questions"]["quantity"] = "Сколько штук записать?"
    changed = tmp_path / "changed.yaml"
    changed.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    fresh = build_container(container.settings.model_copy(update={"qualification_config": str(changed)}), llm=ScriptedLLM([
        make_output("Принял.", intent="buy", product_category="radiators", product_details="радиатор 10 секций", quantity="2 шт", city="Астана", fulfilment="delivery",
                    urgency="this_week")]), embedder=HashEmbedder(), store=container.store, crm=MockCRM(), queue=MemoryQueue(), senders=container.senders)
    try:
        assert fresh.rules.question("quantity") == "Сколько штук записать?"
        assert (await say(fresh, order, chat="u2")).qualification == "WARM"  # the class HOT was removed from the file
    finally:
        await fresh.db_engine.dispose()


async def test_tc04_city_from_the_first_message_is_never_asked(container: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("В какой город доставить?", intent="buy", city="Астана"),
                   make_output("В какой город доставить?", intent="buy", product_category="radiators",
                               product_details="радиатор 10 секций"),
                   make_output("Хорошо.", intent="buy", fulfilment="delivery")]
    for text in ("Здравствуйте, я из Астаны, хочу купить", "Радиатор 10 секций", "Доставка"):
        r = await say(container, text)
        assert "город" not in (r.reply or "").lower(), (text, r.reply, r.fields, r.flags)
    assert r.fields["city"] == "Астана"
    llm.answers = [make_output("Да, есть. В какой город доставить?", intent="buy", fulfilment="delivery")]
    await say(container, "87011234567")  # everything is known now: the card, and still no question about the city
    llm.answers = [make_output("Да, работаем. В какой город доставить?", intent="buy")]
    assert "какой город" not in ((await say(container, "А с частниками работаете?")).reply or "")


async def test_tc09_pauses_grow(container: Container, crm: MockCRM) -> None:
    crm.fail_times = 9
    await say(container, "Позовите менеджера, 87011234567")
    pauses = []
    for _ in range(4):
        async with container.sessionmaker() as s:
            sync = (await s.execute(select(CrmSync))).scalar_one()
            assert sync.status == "failed" and sync.next_try_at is not None
            pauses.append(round((sync.next_try_at - utcnow()).total_seconds() / 60))
            sync.next_try_at = utcnow()
            await s.commit()
        await container.crm_sync.retry_failed()
    assert pauses == sorted(pauses) and pauses[0] >= 1 and pauses[-1] >= 4 * pauses[0]


def _broken() -> list[str]:
    good = make_output("Хорошо.", intent="buy")
    def lead(**kw: object) -> str:
        return json.dumps({**good, "lead": {**good["lead"], **kw}})
    def top(**kw: object) -> str:
        return json.dumps({**good, **kw})
    return ["", "просто текст", "{", "[]", '{"reply": "x"', "null", "{}", '{"reply": 1}', top(reply={"a": 1}), top(lead=[]), top(lead="buy"),
            top(qualification="VERY HOT"), top(qualification=None), top(confidence="много"), top(confidence=None),
            lead(intent="steal"), lead(product_category="cars"), lead(urgency="yesterday"), lead(fulfilment="teleport"),
            lead(project_type="castle")]


def test_tc05_twenty_valid_and_twenty_broken_outputs() -> None:
    valid = [make_output(f"Ответ {i}", confidence=i / 20, qualification=["HOT", "WARM", "COLD"][i % 3],
                         intent=["buy", "price", "availability", "consultation", ""][i % 5], product_category=[*CATS, ""][i % 4],
                         urgency=["today", "this_week", "planning", ""][i % 4], fulfilment=["delivery", "pickup", ""][i % 3])
             for i in range(20)]
    for v in valid:
        assert parse_model_output(json.dumps(v, ensure_ascii=False), CATS).reply == v["reply"]
    broken = _broken()
    assert len(broken) == 20
    for raw in broken:
        with pytest.raises(OutputError) as err:
            parse_model_output(raw, CATS)
        assert str(err.value), raw


async def test_tc06_invalid_output_leaves_no_invalid_lead(container: Container, llm: ScriptedLLM) -> None:
    bad = json.dumps(make_output("x", intent="steal", product_category="cars", city="Марс"))
    llm.answers = [bad, bad]
    r = await say(container, "Нужен котёл")
    assert len(llm.calls) == 2 and r.state == "Handoff"
    async with container.sessionmaker() as s:
        lead = (await s.execute(select(Lead))).scalar_one()
    assert set(lead.fields) <= {"name"}


async def test_tc08_second_run_updates_the_same_lead(container: Container, llm: ScriptedLLM, crm: MockCRM) -> None:
    full = dict(intent="buy", product_category="radiators", product_details="радиатор 10 секций", city="Астана", fulfilment="delivery")
    llm.answers = [make_output("Ок", **full)]
    await say(container, "Радиатор 10 секций, доставка Астана, 87011234567")
    r = await say(container, "Да")
    assert r.state == "Done" and len(crm.leads) == 1
    async with container.sessionmaker() as s:
        lead = (await s.execute(select(Lead))).scalar_one()
        sync = (await s.execute(select(CrmSync))).scalar_one()
        sync.fingerprint = None  # the program stopped before it noted the result: the lead is sent again
        await s.commit()
    await container.crm_sync.sync(lead.id)
    assert len(crm.leads) == 1
    card = next(iter(crm.leads.values()))
    assert card["phone"] == "+77011234567"
    text = json.dumps(card, ensure_ascii=False, default=str)
    assert all(value in text for value in full.values())


async def test_tc11_agent_answers_again_after_release(container: Container, llm: ScriptedLLM) -> None:
    r = await say(container, "Позовите менеджера")
    assert (await say(container, "Алло?")).reply is None
    assert await container.engine.release(r.conversation_id) == "Collecting"  # type: ignore[arg-type]
    llm.answers = [make_output("Какой котёл нужен?", intent="buy", product_category="boilers")]
    again = await say(container, "Нужен котёл")
    assert again.reply and again.state == "Collecting" and sent(container)[-1] == again.reply


async def test_tc14_tc15_price_list_update(tmp_path: Path) -> None:
    head = "Артикул;Наименование;Категория;Цена;Наличие\n"
    kb = tmp_path / "kb"
    kb.mkdir()
    (kb / "price.csv").write_text(head + "A1;Радиатор алюминиевый 500/80;radiators;3200;да\n", encoding="utf-8")
    (kb / "smoke.yaml").write_text("- q: 'радиатор алюминиевый 500/80'\n  expect: 'Радиатор алюминиевый'\n", encoding="utf-8")
    store = KnowledgeStore.connect()
    for version in ("v1", "v2"):  # the smoke test is on: min_pass_rate keeps its default
        rep = await ingest(kb, store, HashEmbedder(), alias="kb_test", categories={"radiators": "Радиаторы"}, version=version)
        assert rep.ok, rep.errors
    assert await store.alias_target("kb_test") == "kb_vv2" and "kb_vv1" in await store.collections("kb_v")
    (kb / "price.csv").write_text(head + "A1;Радиатор алюминиевый 500/80;radiators;-3200;да\n", encoding="utf-8")
    bad = await ingest(kb, store, HashEmbedder(), alias="kb_test", categories={"radiators": "Радиаторы"}, version="v3")
    assert not bad.ok and any("price" in e for e in bad.errors)
    assert await store.alias_target("kb_test") == "kb_vv2"


async def test_tc16_trace_keeps_what_is_needed_to_repeat_the_answer(container: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Какой город?", intent="price", product_category="radiators")]
    await say(container, "Радиатор алюминиевый 500/80, сколько стоит?")
    async with container.sessionmaker() as s:
        trace = (await s.execute(select(LlmTrace))).scalar_one()
    assert trace.model_name and trace.prompt_version == PROMPT_VERSION and trace.retrieved_chunk_ids
    assert trace.latency_ms is not None and trace.raw_output


async def test_tc21_dialogue_in_kazakh(container: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Сәлеметсіз бе! Қай қалаға жеткізу керек?", intent="buy", product_category="radiators")]
    r = await say(container, "Сәлеметсіз бе, маған радиатор керек")
    assert set(r.reply or "") & set("әғқңөұүһі")
    async with container.sessionmaker() as s:
        assert (await s.execute(select(Contact.language))).scalar_one() == "kk"
        assert (await s.execute(select(func.count()).select_from(Conversation))).scalar_one() == 1
