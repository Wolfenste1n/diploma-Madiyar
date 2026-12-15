"""B2B profile: technical insulation supplier (pilot client type)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from leadagent.channels.base import CollectingSender
from leadagent.container import Container, build_container
from leadagent.core.engine import EngineOptions
from leadagent.core.rules import Rules
from leadagent.crm.mock import MockCRM
from leadagent.db.session import create_all
from leadagent.llm.scripted import ScriptedLLM, make_output
from leadagent.queue import MemoryQueue
from leadagent.retrieval.embed import HashEmbedder
from leadagent.retrieval.ingest import ingest
from leadagent.retrieval.store import KnowledgeStore
from tests.conftest import make_settings, say, sent

ROOT = Path(__file__).resolve().parents[2]
PROFILE = ROOT / "profiles" / "technical_insulation"


@pytest.fixture
async def b2b(tmp_path: Path) -> AsyncIterator[tuple[Container, ScriptedLLM, MockCRM]]:
    settings = make_settings(tmp_path, qualification_config=str(PROFILE / "qualification.yaml"),
                             kb_dir=str(PROFILE / "kb"))
    llm, crm = ScriptedLLM([]), MockCRM()
    c = build_container(settings, llm=llm, embedder=HashEmbedder(), store=KnowledgeStore.connect(), crm=crm,
                        queue=MemoryQueue(), senders={"telegram": CollectingSender("telegram")},
                        options=EngineOptions(llm_timeout_s=5))
    if not settings.is_sqlite():
        from leadagent.db.models import Base
        async with c.db_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
    await create_all(c.db_engine)
    rep = await ingest(PROFILE / "kb", c.store, c.embedder, alias=settings.kb_alias, categories=c.rules.categories,
                       min_pass_rate=0.0, version="t")
    assert rep.ok, rep.errors
    yield c, llm, crm
    await c.close()


def test_profile_loads() -> None:
    r = Rules.load(PROFILE / "qualification.yaml")
    assert "pipe_insulation" in r.categories and r.attachment_handoff and r.attachment_class == "HOT"
    assert r.says_unknown("диаметр не знаю") and not r.says_unknown("знаю, 22 мм")
    assert r.city_in("Отгрузка в Темиртау") == "Темиртау"
    assert r.handoff_reason("Нужно КП для тендера") == "out_of_scope"


async def test_specification_file_goes_to_manager_as_hot(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, crm = b2b
    r = await say(c, "", kind="unsupported")
    assert r.handoff_reason == "attachment" and r.qualification == "HOT"
    assert "спецификацию" in (r.reply or "")
    assert not llm.calls  # the model is not asked about a file
    assert crm.notifications and "спецификация" in crm.notifications[-1]
    assert sent(c)[0].startswith("Вам отвечает виртуальный помощник ТеплоДемо")


async def test_urgent_lead_with_unknown_size_goes_to_manager(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [
        make_output("Какой диаметр трубы и толщина изоляции?", intent="buy", product_category="pipe_insulation",
                    urgency="today"),
        make_output("Понял.", intent="buy"),
        make_output("Понял.", intent="buy"),
    ]
    r1 = await say(c, "Нужна изоляция на трубы сегодня, 87011234567")
    assert r1.state.value == "Collecting" and r1.fields["urgency"] == "today"
    r2 = await say(c, "Не знаю диаметр, монтажник уехал")
    assert r2.fields["product_details"] == "не знает, уточнит менеджер"
    assert r2.handoff_reason == "urgent_unknown" and r2.qualification == "HOT"
    assert "срочно" in (r2.reply or "")


async def test_unknown_volume_without_urgency_continues(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [
        make_output("Сколько метров нужно?", intent="buy", product_category="pipe_insulation",
                    product_details="труба 22 мм, изоляция 13 мм"),
        make_output("В какой город нужна поставка?", intent="buy"),
    ]
    await say(c, "Нужна трубная изоляция на трубу 22 мм, толщина 13 мм")
    r = await say(c, "Пока не знаю, считаем объект")
    assert r.fields["quantity"] == "не знает, уточнит менеджер"
    assert r.handoff_reason is None and "город" in (r.reply or "").lower()


async def test_company_is_kept_only_when_the_customer_wrote_it(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, crm = b2b
    llm.answers = [
        make_output("Как к вам обращаться?", intent="buy", product_category="rolls", company="ТОО Выдумка"),
        make_output("Спасибо!", intent="buy", name="Ерлан", company="ТОО «Монтаж Строй»"),
    ]
    r1 = await say(c, "Нужны рулоны 19 мм")
    assert "company" not in r1.fields or not r1.fields.get("company")
    r2 = await say(c, "Ерлан, ТОО Монтаж Строй")
    assert r2.fields["company"] == "ТОО «Монтаж Строй»"


async def test_copied_question_and_unmarked_company_are_dropped(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Уточните размер.", intent="price", product_category="pipe_insulation",
                               product_details="диаметр трубы и толщину изоляции", company="Караганды ертең",
                               city="Караганда")]
    r = await say(c, "Сколько стоит доставка трубки в Караганды ертең?")
    assert not r.fields.get("product_details") and not r.fields.get("company")
    assert "dropped:product_details" in r.flags or any("product_details" in f for f in r.flags)


def test_wrong_delivery_is_a_complaint() -> None:
    r = Rules.load(PROFILE / "qualification.yaml")
    assert r.handoff_reason("Вы привезли не ту толщину, заказывали 19, пришло 13") == "complaint"


async def test_keywords_fix_the_category_and_city_is_normalized(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Принял.", intent="buy", product_category="self_adhesive",
                               product_details="клей и лента", city="Саран", name="Абай")]
    r = await say(c, "Клей для каучуковой изоляции 10 банок и лента, Саран", name=None)
    assert r.fields["product_category"] == "accessories" and "cue:product_category" in r.flags
    assert r.fields["city"] == "Сарань"
    assert not r.fields.get("name")


async def test_other_category_and_company_as_city_are_not_kept(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Спасибо!", intent="other", product_category="other", city="ТОО Термосервис")]
    r = await say(c, "Мы ТОО Термосервис, предлагаем сотрудничество")
    assert not r.fields.get("product_category") and not r.fields.get("city")


async def test_kazakh_dialogue_stays_in_kazakh(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [
        make_output("Түсіндім. Көлемі қанша?", intent="buy", product_category="pipe_insulation",
                    product_details="диаметр 22 мм, қалыңдығы 13 мм"),
        make_output("Жақсы.", intent="buy", quantity="150 метр"),
        make_output("Жақсы.", intent="buy", city="Караганда", urgency="this_week"),
        make_output("Рахмет.", intent="buy"),
    ]
    await say(c, "Сәлеметсіз бе, құбырға оқшаулағыш керек, диаметрі 22 мм, қалыңдығы 13 мм", name="Ақжол")
    r2 = await say(c, "150 метр", name="Ақжол")
    assert "Қай қалаға" in (r2.reply or "")  # the fixed question in Kazakh, not in Russian
    await say(c, "Қарағанды, осы аптада", name="Ақжол")
    r4 = await say(c, "87011223344", name="Ақжол")
    assert r4.state.value == "Confirming" and "Өтінімді тексеріңізші" in (r4.reply or "")
    r5 = await say(c, "Иә", name="Ақжол")
    assert r5.state.value == "Done" and "Өтінім қабылданды" in (r5.reply or "")


async def test_only_one_question_per_reply(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Принял: трубка 22×13. Уточните, пожалуйста, город поставки. Сколько метров нужно?",
                               intent="buy", product_category="pipe_insulation",
                               product_details="трубка 22 мм, 13 мм")]
    r = await say(c, "Нужна трубка 22 на 13")
    assert "город" not in (r.reply or "").lower() and "метров" in (r.reply or "")


async def test_number_words_and_phone_digits(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [
        make_output("Принял.", intent="buy", product_category="pipe_insulation", product_details="трубка 42 мм, 9 мм"),
        make_output("Принял.", intent="buy", quantity="100 метров"),
        make_output("Принял.", intent="buy", quantity="87076667788"),
    ]
    await say(c, "Нужна трубка 42 на 9")
    r2 = await say(c, "сто метров")
    assert r2.fields["quantity"] == "100 метров"
    r3 = await say(c, "87076667788")
    assert r3.fields["quantity"] == "100 метров"  # the phone did not overwrite the amount


async def test_broken_kazakh_reply_is_replaced(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Өлшеміңіздіңіздіңізге айтып, мен коммерческое предложение жасауға мүмкін.",
                               intent="buy", product_category="pipe_insulation")]
    r = await say(c, "Сәлеметсіз бе, құбырға оқшаулағыш керек")
    assert "kk_reply_replaced" in r.flags and "Түсіндім" in (r.reply or "") and "?" in (r.reply or "")


async def test_invoice_for_urgent_lead_stays_warm(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Передам менеджеру.", intent="buy", product_category="pipe_insulation",
                               product_details="трубка 42 мм, 13 мм", quantity="100 метров", urgency="today")]
    r = await say(c, "Нужна трубка 42 на 13, 100 метров сегодня, выставьте счёт на оплату, 87011112233")
    assert r.handoff_reason == "out_of_scope" and r.qualification == "WARM"


async def test_night_notes_wait_for_working_hours() -> None:
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from leadagent.core.notify import ManagerNotifier, WorkHours
    tg = CollectingSender("telegram")
    n = ManagerNotifier(MockCRM(), tg, "42", hours=WorkHours(defer_outside=True))
    night = datetime(2026, 12, 15, 23, 0, tzinfo=ZoneInfo("Asia/Almaty"))
    morning = datetime(2026, 12, 16, 9, 5, tzinfo=ZoneInfo("Asia/Almaty"))
    await n.notify("WARM заявка", urgent=False, now=night)
    await n.notify("HOT заявка", urgent=True, now=night)
    assert [m.text for m in tg.sent] == ["HOT заявка"] and n.deferred == ["WARM заявка"]
    assert await n.flush_deferred(now=night) == 0
    assert await n.flush_deferred(now=morning) == 1 and "WARM заявка" in tg.sent[-1].text and not n.deferred
