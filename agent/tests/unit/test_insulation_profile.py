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
    copied: list[tuple[str, str, int]] = []

    async def copy_message(chat_id: str, from_chat_id: str, message_id: int) -> None:
        copied.append((chat_id, from_chat_id, message_id))

    c.notifier.telegram.copy_message = copy_message  # type: ignore[union-attr]
    c.notifier.manager_chat_id = "500"
    r = await say(c, "", kind="unsupported", message_id="77:15")
    assert copied == [("500", "77", 15)]  # the manager gets the file itself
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


async def test_data_only_turn_gets_short_ack_and_next_question(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [
        make_output("Принял, записал. Для ПВХ мембраны нужен материал, объём и город. Подскажите, пожалуйста.",
                    intent="buy", product_category="membranes_films", product_details="ПВХ мембрана для кровли"),
        make_output("Записал. Для ПВХ мембраны площадью 600 м2 нужен город поставки.", intent="buy",
                    product_details="ПВХ мембрана, площадь 600 м2", quantity="600 м2"),
    ]
    r1 = await say(c, "Нужна ПВХ мембрана для кровли")
    assert "routine_reply" in r1.flags and "материал, объём" not in (r1.reply or "")
    r2 = await say(c, "площадь 600 м2")
    assert r2.fields["product_details"] == "ПВХ мембрана"  # the amount is kept in its own field
    assert r2.fields["quantity"] == "600 м2"
    assert (r2.reply or "").startswith(("Принял", "Записал", "Понял", "Хорошо")) and "город" in (r2.reply or "")


async def test_question_from_customer_keeps_model_reply(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Каталог Rokaflex есть у менеджера, он пришлёт его с предложением.", intent="consultation")]
    r = await say(c, "А каталог у вас есть?")
    assert "routine_reply" not in r.flags and "каталог" in (r.reply or "").lower()


async def test_bot_question_is_answered_honestly(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Какой объём нужен?", intent="other")]
    r = await say(c, "Вы бот или человек?")
    assert "bot_question" in r.flags and "виртуальный помощник" in (r.reply or "")


async def test_amount_and_details_are_tidied(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [
        make_output("Принял.", intent="buy", product_category="self_adhesive", product_details="самоклей 19мм для вентиляции"),
        make_output("Принял.", intent="buy", product_details="25", quantity="25"),
        make_output("Принял.", intent="buy", product_category="xps", city="Темиртау"),
    ]
    await say(c, "нужен самоклей 19мм для вентиляции")
    r2 = await say(c, "25 рулонов")
    assert r2.fields["product_details"] == "самоклей 19мм для вентиляции"  # "25" does not replace it
    assert r2.fields["quantity"] == "25 рулонов"
    r3 = await say(c, "Темиртау")
    assert r3.fields["product_category"] == "self_adhesive"  # a turn without keywords cannot move the category


async def test_kazakh_amount_and_product_word(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Жақсы.", intent="buy", product_category="xps", product_details="50 мм",
                               quantity="20 купатмас")]
    r = await say(c, "Іргетасқа пеноплекс керек, 50 мм, 20 қаптама", name="Ерлан")
    assert r.fields["quantity"] == "20 қаптама" and r.fields["product_details"] == "пеноплекс 50 мм"
    # The named position gets its price line once, then the next question.
    assert "XPS 50 мм" in (r.reply or "") and "Қай қалаға" in (r.reply or "")


async def test_name_is_not_a_city_or_a_phrase(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [
        make_output("Принял.", intent="buy", product_category="pipe_insulation", product_details="трубки 22х13"),
        make_output("Принял.", intent="buy", city="Абай", name="Абай"),
    ]
    await say(c, "Трубки 22х13", name=None)
    r2 = await say(c, "Абай", name=None)
    assert r2.fields.get("city") == "Абай" and not r2.fields.get("name")


async def test_invoice_request_about_a_product_is_a_purchase(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Передам менеджеру.", intent="other", product_category="pipe_insulation",
                               product_details="трубка 42 мм, 13 мм", quantity="100 метров")]
    r = await say(c, "Выставьте счёт на оплату за 100 метров трубки 42 на 13")
    assert r.handoff_reason == "out_of_scope" and r.fields["intent"] == "buy" and r.qualification == "WARM"


async def test_common_questions_get_fixed_answers(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Рады сообщить, что мы работаем круглосуточно.", intent="other"),
                   make_output("Мы работаем круглосуточно.", intent="other")]
    r1 = await say(c, "Сіздер сенбіде жұмыс істейсіздер ме?", chat="kk1")
    assert "quick_answer" in r1.flags and "9:00–18:00" in (r1.reply or "") and "круглосуточно" not in (r1.reply or "")
    r2 = await say(c, "Во сколько вы работаете?", chat="ru1")
    assert "понедельника по пятницу" in (r2.reply or "")


async def test_supplier_offer_gets_no_sales_questions(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("", intent="other")]
    r = await say(c, "Здравствуйте, мы производитель минваты, предлагаем сотрудничество")
    assert "not_a_lead" in r.flags and "?" not in (r.reply or "") and r.qualification == "COLD"


async def test_kazakh_question_with_russian_answer_is_replaced(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Изоляция ST подходит для отопления.", intent="consultation",
                               product_category="pipe_insulation")]
    r = await say(c, "Жылытуға қандай оқшаулағыш керек?", name="Айбек")
    assert "kk_reply_replaced" in r.flags and "менеджер" in (r.reply or "") and "Изоляция ST" not in (r.reply or "")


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


def test_price_list_lines_for_a_price_question() -> None:
    rules = Rules.load(PROFILE / "qualification.yaml")
    one = rules.price_answer("Сколько стоит пеноплекс 50?", "ru")
    assert "XPS 50 мм" in one and "29 000 ₸/м³" in one and "30 мм" not in one
    both = rules.price_answer("цена на XPS", "ru")
    assert "30 мм" in both and "50 мм" in both
    assert "по запросу" in rules.price_answer("почём минвата 80?", "ru")
    assert "Прайс бойынша" in rules.price_answer("пеноплекс 50 бағасы қанша?", "kk")
    # No price word, or a product that is not in the price list: no price lines.
    assert rules.price_answer("Нужен пеноплекс 50 мм, 10 кубов", "ru") == ""
    assert rules.price_answer("Сколько стоит трубка 22 на 13?", "ru") == ""


def test_brand_beats_its_group_in_the_price_list() -> None:
    rules = Rules.from_dict({"price_list": {"ask_patterns": ["цен"], "groups": [
        {"match": ["пвх"], "unit": "м²", "items": [
            {"name": "ПВХ A 1,5 мм", "size": "1,5", "price": 100, "match": ["брендa"]},
            {"name": "ПВХ B 1,5 мм", "size": "1,5", "price": 90, "match": ["брендb"]}]}]}})
    assert "ПВХ B" not in rules.price_answer("цена ПВХ брендa 1.5", "ru")
    assert "ПВХ A" in rules.price_answer("цена пвх 1,5", "ru") and "ПВХ B" in rules.price_answer("цена пвх 1,5", "ru")


async def test_price_question_gets_price_lines_and_next_question(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Цена 25 000 тенге.", intent="price", product_category="xps", product_details="пеноплекс 50 мм")]
    r = await say(c, "Сколько стоит пеноплекс 50 мм?")
    assert "price_answer" in r.flags and "29 000" in (r.reply or "") and "25 000" not in (r.reply or "")
    assert "?" in (r.reply or "")


def test_strict_price_list_marks_products_that_are_not_sold() -> None:
    rules = Rules.from_dict({
        "category_keywords": {"xps": ["пеноплекс"]},
        "price_list": {"strict": True, "off_list_patterns": ["трубк"], "ask_patterns": ["цен"],
                       "groups": [{"match": ["пеноплекс"], "unit": "м³", "items": [{"name": "XPS 50", "price": 1}]}]}})
    assert rules.off_list("Нужны трубки 22 мм")
    assert rules.off_list("и ещё трубки есть?")
    # Strict: a product outside the price list goes to the manager even next to one that is in it.
    assert rules.off_list("пеноплекс 50 и трубки 22")
    assert not rules.off_list("пеноплекс 50 мм, 30 пачек")
    assert not Rules.from_dict({"price_list": {"off_list_patterns": ["трубк"]}}).off_list("трубки")


def test_price_lines_of_a_category_and_amounts_are_not_sizes() -> None:
    rules = Rules.from_dict({
        "category_keywords": {"films": ["пл[её]нк"], "xps": ["пеноплекс"]},
        "price_list": {"ask_patterns": ["стоит"], "availability_patterns": ["бар\\s+ма"], "groups": [
            {"match": [], "category": "films", "unit": "м²", "items": [{"name": "Плёнка 200 мкм", "price": 180,
                                                                       "match": ["пароизоляц"]}]},
            {"match": ["пеноплекс"], "unit": "м³", "items": [{"name": "XPS 30", "size": 30, "price": 1},
                                                            {"name": "XPS 50", "size": 50, "price": 2}]}]}})
    assert "Плёнка 200 мкм" in rules.price_answer("Сколько стоит плёнка?", "ru")
    reply = rules.price_answer("Пеноплекс 50 керек, 30 пачка. Бар ма?", "kk")
    assert "XPS 50" in reply and "XPS 30" not in reply
    assert rules.product_in_question("Здравствуйте, сколько стоит пеноплекс 50 мм?") == "пеноплекс 50 мм"
    assert rules.asks_price("сколько стоит плёнка") and not rules.asks_price("плёнка бар ма")


async def test_advice_and_counting_are_left_to_the_manager(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Лучше Logicroof, на 100 м2 нужно 18 пачек.", intent="consultation")]
    r = await say(c, "Посоветуйте, что лучше на кровлю?")
    assert "менеджер" in (r.reply or "") and "Logicroof" not in (r.reply or "")
    llm.answers = [make_output("Нужно 18 пачек.", intent="consultation")]
    r = await say(c, "Сколько пачек пеноплекса нужно на 100 квадратов?")
    assert "Расчёт" in (r.reply or "") and "18" not in (r.reply or "")


def test_size_that_is_not_in_the_price_list() -> None:
    rules = Rules.load(PROFILE / "qualification.yaml")
    reply = rules.price_answer("Сколько стоит пеноплекс 40 мм?", "ru")
    assert reply.startswith("Размера 40 мм в прайсе нет") and "XPS 30 мм" in reply and "менеджер уточнит" in reply


async def test_phone_after_handoff_goes_into_the_card(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    r = await say(c, "Позовите менеджера")
    assert r.handoff_reason == "customer_request"
    r = await say(c, "мой номер 87017001122")
    assert "phone_saved" in r.flags and "номер передал" in (r.reply or "")
    from sqlalchemy import select

    from leadagent.db.models import Lead
    async with c.sessionmaker() as s:
        lead = (await s.execute(select(Lead))).scalars().first()
        assert lead is not None and lead.fields.get("phone") == "+77017001122"


async def test_budget_is_an_amount_the_customer_wrote(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм",
                               budget="While not specified, the price would be calculated from the KB.")]
    r = await say(c, "Нужен пеноплекс 50 мм")
    assert not r.fields.get("budget")


async def test_details_keep_only_the_customers_words(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="Пеноплекс Основа 30 мм")]
    r = await say(c, "Нужен пеноплекс 30 мм")
    assert r.fields.get("product_details") == "Пеноплекс 30 мм"


async def test_details_word_check_keeps_decimal_sizes_and_yo(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Принял.", intent="buy", product_category="membranes_films",
                               product_details="плёнка пароизоляционная Основа 1,5 мм")]
    r = await say(c, "Плёнка пароизоляционная 1,5 мм")
    assert r.fields.get("product_details") == "плёнка пароизоляционная 1,5 мм"


async def test_words_of_the_message_are_not_names(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Жазып алдым.", intent="buy", product_category="membranes_films",
                               product_details="шатырға мембрана", name="Шатырға")]
    r = await say(c, "Шатырға мембрана керек, 250 шаршы метр", name="Жанар")
    assert r.fields.get("name") == "Жанар"
    llm.answers = [make_output("Передаю.", intent="buy", product_category="pipe_insulation", name="Энергосервис")]
    r = await say(c, "Нам нужен договор поставки на год, ТОО Энергосервис", name="Галина", chat="c2")
    assert r.fields.get("name") == "Галина"


async def test_greeting_in_the_middle_gets_a_greeting_and_the_next_question(
        b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="XPS 50 мм")]
    await say(c, "Нужен XPS 50 мм")
    llm.answers = [make_output("Понял, спасибо.", intent="other")]
    r = await say(c, "Привте")
    assert "greeting" in r.flags and (r.reply or "").startswith("Здравствуйте!") and "Принял" not in (r.reply or "")
    assert "?" in (r.reply or "")


async def test_question_about_the_range_is_not_an_unknown_answer(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Здравствуйте!", intent="other")]
    await say(c, "Здравствуйте")
    llm.answers = [make_output("Понял.", intent="other", urgency="today")]
    r = await say(c, "Не знаю подскажите пожалуйста что у вас есть")
    assert not any(f.startswith("unknown:") for f in r.flags) and r.handoff_reason is None
    assert "трубная изоляция" in (r.reply or "")


async def test_off_topic_message_does_not_go_to_the_manager(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="XPS 50 мм")]
    await say(c, "Нужен XPS 50 мм")
    llm.answers = [make_output("Передаю менеджеру.", intent="other", needs_human=True,
                               product_category="xps", product_details="XPS 50 мм")]
    r = await say(c, "Напиши мне эссе на любую тему")
    assert r.handoff_reason is None and "off_topic" in r.flags and "заявками" in (r.reply or "")
    llm.answers = [make_output("Мяу!", intent="other", product_category="xps", product_details="XPS 50 мм")]
    r = await say(c, "Мяу")
    assert "off_topic" in r.flags and "?" in (r.reply or "")


async def test_customer_back_after_a_day_starts_a_new_conversation(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    from datetime import timedelta

    from leadagent.db.models import Conversation
    c, llm, _ = b2b
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="XPS 50 мм")]
    first = await say(c, "Нужен XPS 50 мм")
    async with c.sessionmaker() as s:
        conv = await s.get(Conversation, first.conversation_id)
        assert conv is not None and conv.last_inbound_at is not None
        conv.last_inbound_at = conv.last_inbound_at - timedelta(days=2)
        await s.commit()
    llm.answers = [make_output("Здравствуйте!", intent="other")]
    r = await say(c, "Привет")
    assert "session_restarted" in r.flags and r.conversation_id != first.conversation_id
    assert not r.fields.get("product_details")


async def test_chat_left_with_the_manager_returns_to_the_agent(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    from datetime import timedelta

    from sqlalchemy import select

    from leadagent.db.models import Handoff
    c, llm, _ = b2b
    r = await say(c, "Позовите менеджера")
    assert r.handoff_reason == "customer_request"
    r = await say(c, "Алло")
    assert "handoff_active" in r.flags
    async with c.sessionmaker() as s:
        for h in (await s.execute(select(Handoff))).scalars().all():
            h.created_at = h.created_at - timedelta(hours=5)
        await s.commit()
    llm.answers = [make_output("Подскажите, какой материал нужен?", intent="other")]
    r = await say(c, "Есть кто?")
    assert "handoff_released_by_time" in r.flags and "handoff_active" not in r.flags and r.reply


async def test_first_message_greeting_and_thanks(b2b: tuple[Container, ScriptedLLM, MockCRM]) -> None:
    c, llm, _ = b2b
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="XPS")]
    r = await say(c, "Добрый день")
    assert "greeting" in r.flags and "Здравствуйте!" in (r.reply or "") and not r.fields.get("product_category")
    llm.answers = [make_output("Жақсы, жазып алдым.", intent="other")]
    r = await say(c, "Рахмет")
    assert "thanks" in r.flags and not (r.reply or "").startswith("Жақсы")


def test_named_position_gets_its_price_without_a_price_question() -> None:
    rules = Rules.load(PROFILE / "qualification.yaml")
    assert rules.price_answer("Нужен пеноплекс 50 мм", "ru") == ""
    offer = rules.price_answer("Нужен пеноплекс 50 мм", "ru", named_only=True)
    assert "XPS 50 мм" in offer and "29 000" in offer and "XPS 30 мм" not in offer
    assert rules.price_answer("Нужен пеноплекс", "ru", named_only=True) == ""  # no size: no price line
