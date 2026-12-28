"""Hard dialogues from the synthetic set of 25 December: fragments, corrections, wishes, Latin letters, Kazakh without its letters."""

from __future__ import annotations

from datetime import date

import pytest

from leadagent.core.card_fields import without_counts_as_sizes
from leadagent.core.spelling import (
    kazakh_letters,
    phone_in_words,
    phone_with,
    readable,
    replaced_number,
    typed_in_latin,
)
from leadagent.core.textutil import deadline_in, find_phone, looks_like_question
from leadagent.llm.scripted import make_output
from tests.conftest import say
from tests.unit.test_context import Shop, seller, shop  # noqa: F401

TODAY = date(2026, 12, 25)
OK = make_output("Принял.", intent="buy")


@pytest.mark.parametrize(("typed", "read"), [
    ("skolko stoit list?", "сколко стоит лист?"), ("voz'mu 25 listov", "возьму 25 листов"), ("kelesi aptada", "келесі аптада"),
    ("penoplex 50mm nado", "penoplex 50мм надо"), ("da, verno", "да, верно"), ("Logicroof V-RP 1.5", "Logicroof V-RP 1.5"),
    ("How much is delivery?", "How much is delivery?"), ("order@example.kz", "order@example.kz")])
def test_latin_letters_become_cyrillic(typed: str, read: str) -> None:
    assert readable(typed, keep={"penoplex", "logicroof"}) == read


def test_language_of_a_latin_message_is_not_guessed_from_brands() -> None:
    assert not typed_in_latin("Carbon ECO 50") and typed_in_latin("Salem! Minvata bar ma")
    assert readable("Sergei", latin=True) == "Сергей" and readable("Sergei") == "Sergei"


@pytest.mark.parametrize(("typed", "read"), [
    ("сарсенбиге", "сәрсенбіге"), ("5 кантарга", "5 қаңтарга"), ("жиырма бес парак", "жиырма бес парақ"),
    ("отызыншы желтоқсанда", "30 желтоқсанда"), ("жиырма бесінші қаңтар", "25 қаңтар"), ("Караганда, сорок рулонов", "Караганда, сорок рулонов")])
def test_kazakh_without_its_letters(typed: str, read: str) -> None:
    assert kazakh_letters(typed) == read


@pytest.mark.parametrize(("text", "expected"), [
    ("мамырдың ортасында", "planning"), ("31-не дейін", "this_week"), ("қар ерігенде", "planning"), ("сәрсенбіге", "this_week"), ("5 қаңтарга", "planning")])
def test_kazakh_deadlines(text: str, expected: str) -> None:
    assert deadline_in(text, TODAY) == expected


def test_phone_in_words_and_its_corrections() -> None:
    assert find_phone(phone_in_words("телефон восемь семьсот один сто двадцать три сорок пять шестьдесят семь")) == "+77011234567"
    assert phone_in_words("сорок пять рулонов, три пачки") == "сорок пять рулонов, три пачки"
    assert replaced_number("в конце 76, а не 67") == ("67", "76") and replaced_number("701 емес 771") == ("701", "771")
    assert phone_with("+77011234567", "67", "76", "в конце 76, а не 67") == "+77011234576"
    assert phone_with("+77011234567", "701", "771", "701 емес 771") == "+77711234567"
    assert phone_with("+77011234512", "12", "21", "12 емес 21") == ""  # stands twice: not clear which one


def test_where_as_a_part_of_about_is_not_a_question() -> None:
    assert not looks_like_question("көктемде, где-то в марте") and looks_like_question("а где забрать")


async def order(c, llm, *extra: str):  # noqa: ANN001, ANN201
    """A complete request on the confirmation step."""
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="20 листов",
                               city="Караганда", urgency="this_week")] + [OK] * 12
    r = await say(c, "Нужен пеноплекс 50 мм, 20 листов, Караганда, на этой неделе, 87011234567")
    assert r.state == "Confirming"
    return r


async def test_fragments_do_not_end_in_a_handoff(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [OK] * 12
    for text in ("добрый", "мне это", "на лоджию"):
        r = await say(c, text)
        assert r.handoff_reason is None, text
    assert (await say(c, "пеноплекс 50 мм")).fields["product_category"] == "xps"


async def test_data_for_another_field_is_not_a_refusal(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="6 пачек")] + [OK] * 12
    await say(c, "Нужен пеноплекс 50 мм, 6 пачек, на этой неделе")
    for text in ("караганда, степной 3", "счёт на две фирмы, два счёта", "к воскресенью", "заберу сам"):
        r = await say(c, text)
        assert r.handoff_reason is None, text
    assert "два счёта" in r.fields["wishes"]


@pytest.mark.parametrize("text", ["да, только не звоните", "Да, и проверьте перед отправкой", "договорились, да"])
async def test_yes_with_a_wish_confirms(seller: Shop, text: str) -> None:  # noqa: F811
    c, llm = seller
    await order(c, llm)
    r = await say(c, text)
    assert r.state == "Done" and ("договор" in text or text in r.fields["wishes"])


async def test_yes_with_a_change_does_not_confirm(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    await order(c, llm)
    r = await say(c, "да, только 30 листов")
    assert r.state == "Confirming" and r.fields["quantity"] == "30 листов"


async def test_part_of_the_phone_is_corrected(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    await order(c, llm)
    r = await say(c, "подождите, в конце 76, а не 67")
    assert r.state == "Confirming" and r.fields["phone"] == "+77011234576" and "+77011234576" in (r.reply or "")
    assert r.fields["quantity"] == "20 листов"


async def test_remark_that_changes_nothing_is_shown_in_the_card(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    await order(c, llm)
    r = await say(c, "там въезд со двора узкий")
    assert r.state == "Confirming" and "въезд со двора" in r.fields["wishes"] and "въезд со двора" in (r.reply or "")


async def test_do_not_call_is_a_wish_not_a_request_for_a_person(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="6 пачек", city="Караганда")] + [OK] * 5
    await say(c, "Нужен пеноплекс 50 мм, 6 пачек, Караганда, 87011234567")
    r = await say(c, "не звоните, пишите в ватсап, он на другом номере 8 771 123 45 67")
    assert r.handoff_reason is None and r.fields["phone"] == "+77011234567" and "8 771 123 45 67" in r.fields["wishes"]


async def test_list_of_products_keeps_its_lines(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", quantity="30 листов")] * 9
    r = await say(c, "Запишите сразу три позиции: пеноплекс 50 мм 30 листов, мастика 3 ведра, геотекстиль 300 100 м2")
    assert r.fields["product_details"] == "пеноплекс 50 мм 30 листов; мастика 3 ведра; геотекстиль 300 100 м2"
    assert r.fields["quantity"] == "30 листов; 3 ведра; 100 м2" and "Какой материал" not in (r.reply or "")
    assert (await say(c, "мастику уберите, нашли в гараже")).fields["quantity"] == "30 листов; 100 м2"
    r = await say(c, "а геотекстиля не 100, а 150 м2")
    assert r.fields["product_details"] == "пеноплекс 50 мм 30 листов; геотекстиль 300 150 м2" and r.fields["quantity"] == "30 листов; 150 м2"
    r = await say(c, "Караганда")
    assert r.fields["product_details"] == "пеноплекс 50 мм 30 листов; геотекстиль 300 150 м2"


async def test_first_choice_comes_back(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="stone_wool", product_details="роклайт 50 мм", quantity="6 пачек"),
                   make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"), OK, OK]
    await say(c, "Нужен роклайт 50 мм, 6 пачек")
    assert (await say(c, "нет, лучше пеноплекс 50 мм")).fields["product_category"] == "xps"
    r = await say(c, "дорого, вернёмся к первому варианту")
    assert r.fields["product_category"] == "stone_wool" and "роклайт" in r.fields["product_details"].lower()


async def test_sizes_are_not_an_amount(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс", quantity="100 мм на подиум, 30 мм на короб"), OK, OK]
    r = await say(c, "Нужен пеноплекс, 100 мм на подиум и 30 мм на короб")
    assert not r.fields.get("quantity")


async def test_name_next_to_the_phone(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    c.rules.ask_name = True
    llm.answers = [OK] * 3
    assert (await say(c, "8 701 123 45 67, Камилла")).fields["name"] == "Камилла"


async def test_upset_customer_gets_an_apology_and_goes_on(seller: Shop) -> None:  # noqa: F811
    import re
    c, llm = seller
    c.rules.grievance_patterns = [re.compile(r"вместо\s+\d+\s+привезли")]
    c.rules.messages |= {"grievance": "Извините, что так вышло. Передал ваши слова менеджеру."}
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="15 листов")] * 3
    r = await say(c, "Вы мне в ноябре вместо 50 привезли 30 мм")
    assert r.handoff_reason is None and (r.reply or "").startswith("Извините, что так вышло") and not r.fields.get("product_details")
    assert any("недоволен" in n for n in c.notifier.sent)
    assert "50" in (await say(c, "ещё пеноплекс 50 мм надо, 15 листов")).fields["product_details"]


async def test_latin_dialogue_reaches_the_card(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="penoplex 50mm")] + [OK] * 8
    await say(c, "Zdravstvuite, penoplex 50mm nado")
    assert (await say(c, "voz'mu 25 listov")).fields["quantity"] == "25 листов"
    assert (await say(c, "Karaganda, Prishahtinsk")).fields["city"] == "Караганда"
    assert (await say(c, "na sleduyushei nedele")).fields["urgency"] == "planning"
    await say(c, "8 701 123 45 67")
    assert (await say(c, "da, verno")).state == "Done"


async def test_phone_is_not_an_amount(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")] + [OK] * 5
    await say(c, "Нужен пеноплекс 50 мм")
    r = await say(c, "телефон восемь семьсот один сто двадцать три сорок пять шестьдесят семь")
    assert r.fields["phone"] == "+77011234567" and not r.fields.get("quantity")
    assert (await say(c, "ну сорок пять")).fields["quantity"] == "45"


async def test_town_with_a_name_of_a_man_and_a_bare_month(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    c.rules.ask_name = True
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="20 листов"),
                   make_output("Принял.", intent="buy", city="Абай", name="Абай"), OK]
    await say(c, "Нужен пеноплекс 50 мм, 20 листов")
    r = await say(c, "Абай, частный сектор")
    assert r.fields["city"] == "Абай" and not r.fields.get("name")
    assert (await say(c, "май")).fields["urgency"] == "planning"


async def test_words_without_changes_do_not_remove_a_line(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [OK] * 3
    r = await say(c, "Запишите: пеноплекс 50 мм 30 листов, мастика 3 ведра")
    listed = r.fields["product_details"]
    assert (await say(c, "пеноплекс без изменений")).fields["product_details"] == listed


async def test_training_crm_writes_a_card_with_a_call_time(tmp_path) -> None:  # noqa: ANN001
    from datetime import datetime

    from leadagent.crm.base import LeadCard
    from leadagent.crm.mock import MockCRM
    crm = MockCRM(log_path=str(tmp_path / "crm.jsonl"))
    card = LeadCard(key="k", title="t", qualification="HOT", name=None, phone=None, city=None, summary="", missing=[], source="test", due=datetime(2026, 12, 25, 12))
    assert await crm.upsert_lead(card) == "1" and "2026-12-25" in (tmp_path / "crm.jsonl").read_text()


async def test_sides_of_a_house_and_batches_are_not_the_amount(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"),
                   make_output("Принял.", intent="buy", quantity="3 метра"), make_output("Принял.", intent="buy", quantity="1500 листов"),
                   make_output("Принял.", intent="buy", quantity="500 листов")]
    await say(c, "Нужен пеноплекс 50 мм")
    assert (await say(c, "дом 10 на 8, высота стен 3 метра")).fields["quantity"] == "дом 10 на 8, высота стен 3 метра"
    assert (await say(c, "нет, лучше 1500 листов")).fields["quantity"] == "1500 листов"
    r = await say(c, "тремя партиями по 500 листов")
    assert r.fields["quantity"] == "1500 листов" and "партиями" in r.fields["wishes"]


async def test_stock_question_is_not_a_deadline(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Уточню.", intent="availability", product_category="xps", product_details="пеноплекс 50 мм", urgency="today")]
    assert not (await say(c, "пеноплекс 50 мм есть в наличии прямо сейчас?")).fields.get("urgency")


def test_wishes_reach_the_deal() -> None:
    from leadagent.core.cards import lead_card
    from leadagent.crm.bitrix24 import FIELDS
    from tests.unit.test_dialogue_fixes import RULES
    card = lead_card(key="k", channel="telegram", fields={"product_category": "xps", "wishes": "звоните после 18:00", "asks_terms": "нужен договор"},
                     qualification="WARM", missing=[], rules=RULES, messages=[])
    assert card.fields["wishes"] == "звоните после 18:00" and "UF_CRM_LA_TERMS" in FIELDS


@pytest.mark.parametrize("text", ["Удалите, пожалуйста, мои данные", "удалите мой номер", "Сотрите переписку"])
def test_request_to_delete_data_goes_to_a_person(text: str) -> None:
    from tests.unit.test_dialogue_fixes import RULES
    assert RULES.handoff_reason(text) == "customer_request"


async def test_question_about_another_product_does_not_change_the_order(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 20 мм", quantity="2 листа"),
                   make_output("Уточню.", intent="buy", product_category="waterproofing", product_details="рубероид наплавляемый")]
    await say(c, "Нужен пеноплекс 20 мм, 2 листа")
    r = await say(c, "а рубероида наплавляемого пол-рулона отрежете?")
    assert r.fields["product_category"] == "xps" and r.fields["product_details"] == "пеноплекс 20 мм"


async def test_amount_in_kazakh_words_wins_over_the_model(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Жақсы.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"), make_output("Жақсы.", intent="buy", quantity="20 куб")]
    await say(c, "Пеноплекс 50 мм керек")
    assert (await say(c, "жиырма бес парак")).fields["quantity"] == "25 парақ"


def test_wishes_are_written_into_the_deal_field() -> None:
    from leadagent.core.cards import lead_card
    from leadagent.crm.bitrix24 import FIELDS, Bitrix24CRM
    from tests.unit.test_dialogue_fixes import RULES
    crm = Bitrix24CRM.__new__(Bitrix24CRM)
    crm.own_fields = set(FIELDS)
    card = lead_card(key="k", channel="telegram", fields={"product_category": "xps", "wishes": "звоните после 18:00", "asks_terms": "нужен договор"},
                     qualification="WARM", missing=[], rules=RULES, messages=[])
    assert crm._own_values(card)["UF_CRM_LA_TERMS"] == "нужен договор; звоните после 18:00"


def test_time_of_the_call_is_a_setting_of_the_client() -> None:
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from leadagent.core.rules import _work_hours
    now = datetime(2026, 12, 25, 11, 0, tzinfo=ZoneInfo("Asia/Almaty"))
    assert _work_hours({}).next_call(True, now).minute == 15
    assert _work_hours({"hot_call_minutes": 30}).next_call(True, now).minute == 30


@pytest.mark.parametrize(("text", "written", "kept"), [
    ("пеноплекс 50, 30 листов в Караганду", "Пеноплекс 50 мм, Пеноплекс 30 мм", "Пеноплекс 50 мм"),
    ("пеноплекс 50, 30 листов в Караганду", "Пеноплекс 50 и 30 мм", "Пеноплекс 50 мм"),
    ("тогда пеноплекс 50, 30 листов", "Пеноплекс 50 мм 30 мм", "Пеноплекс 50 мм"),
    ("пеноплекс 50, листов 30", "Пеноплекс 50 мм, 30 мм", "Пеноплекс 50 мм"),
    ("пеноплекс, 30 листов", "Пеноплекс 30 мм", "Пеноплекс"),
    ("пеноплекс 50, 100 упаковок", "Пеноплекс 50 мм, 100 мм", "Пеноплекс 50 мм"),
    ("елулік пеноплекс, 30 парақ", "Пеноплекс 50 мм, 30 мм", "Пеноплекс 50 мм"),
    ("пеноплекс 50 и 30 мм, 40 листов", "Пеноплекс 50 и 30 мм", "Пеноплекс 50 и 30 мм"),
    ("пеноплекс 30 мм, 30 листов", "Пеноплекс 30 мм", "Пеноплекс 30 мм"),
    ("пеноплекс 3 см, 30 листов", "Пеноплекс 30 мм", "Пеноплекс 30 мм"),
    ("пеноплекс 30, 30 листов", "Пеноплекс 30 мм", "Пеноплекс 30 мм"),
    ("пеноплекс тридцатка, 30 листов", "Пеноплекс 30 мм", "Пеноплекс 30 мм"),
    ("пеноплекс 50 20 листов и 30 10 листов", "Пеноплекс 50 мм, Пеноплекс 30 мм", "Пеноплекс 50 мм, Пеноплекс 30 мм")])
def test_number_of_sheets_is_not_a_thickness(text: str, written: str, kept: str) -> None:
    assert without_counts_as_sizes(written, [text]) == kept


async def test_number_of_sheets_stays_out_of_the_product(seller: Shop) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="Пеноплекс 50 мм, Пеноплекс 30 мм", quantity="30 листов")]
    r = await say(c, "тогда пеноплекс 50, 30 листов в Караганду")
    assert r.fields["product_details"] == "Пеноплекс 50 мм" and r.fields["quantity"] == "30 листов"
