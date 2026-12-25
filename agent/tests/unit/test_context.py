"""Answers in the context of the dialogue: sizes, follow-up prices, questions without a ready answer, plain answers."""

from __future__ import annotations

from datetime import date

import pytest

from leadagent.container import Container
from leadagent.core.phrases import _deadline_words, _own_gender, _without_lead_in
from leadagent.core.textutil import deadline_answer, deadline_in, detect_language, slang_sizes
from leadagent.llm.scripted import ScriptedLLM, make_output
from tests.conftest import say
from tests.unit.test_dialogue_fixes import shop  # noqa: F401

Shop = tuple[Container, ScriptedLLM]


@pytest.fixture
def seller(shop: Shop) -> Shop:  # noqa: F811
    """The profile with the settings of a shop: sizes are asked, questions do not stop the dialogue."""
    r = shop[0].rules
    r.model_handoff, r.fast_answers, r.size_slang = "soft", True, ["xps"]
    r.details_need = {"xps": {"pattern": r"\d", "ru": "Какая толщина нужна?", "kk": "Қандай қалыңдық керек?"}}
    r.messages |= {"question_passed": "Передал вопрос менеджеру.", "terms_passed": "Счёт оформит менеджер.", "off_list_soft": "В прайсе этого нет."}
    r.unit_question = {"ru": "{n} — это листы или м²?"}
    r.questions_again = {"ru": {"quantity": "Сколько нужно?"}, "kk": {}}
    return shop


@pytest.mark.parametrize(("text", "expected"), [
    ("пеноплекс 5ка", "пеноплекс 50 мм"), ("пятёрка нужна", "50 мм нужна"), ("5 см", "50 мм"), ("10см вата", "100 мм вата"), ("2,5 см", "25 мм"),
    ("30 мм", "30 мм"), ("сотка", "100 мм"), ("пеноплекс елулік", "пеноплекс 50 мм"), ("полтинник бери", "50 мм бери"), ("Пеноплекс пятёрка, 50 мм", "Пеноплекс 50 мм"), ("50х60 см", "50х60 см"), ("карта 5 кассир", "карта 5 кассир")])
def test_slang_sizes(text: str, expected: str) -> None:
    assert slang_sizes(text) == expected


@pytest.mark.parametrize(("text", "asked", "expected"), [
    ("К 1 января", True, "К 1 января"), ("ну наверное в апреле", True, "в апреле"), ("на этой неделе надо", True, "на этой неделе"),
    ("Нужен пеноплекс 50 мм в Астану до 15 января, доставка", False, "до 15 января"), ("срочно надо 20 листов", False, "срочно"),
    ("нужно 30 пачек", False, "")])
def test_deadline_words(text: str, asked: bool, expected: str) -> None:
    assert _deadline_words(text, asked) == expected


def test_small_helpers() -> None:
    from leadagent.core.textutil import deadline_spelling
    from tests.unit.test_dialogue_fixes import RULES
    assert deadline_spelling("на этай ниделе") == "на этой неделе" and deadline_spelling("К 1 Января") == "К 1 Января"
    assert RULES.name_in_answer("АЛЕКСЕЙ") == "Алексей"
    assert _own_gender("Приняла, Айгуль. Она приняла решение.") == "Принял, Айгуль. Она приняла решение."
    assert _without_lead_in("ладно, запишите: мембрана 1,5 и геотекстиль") == "мембрана 1,5 и геотекстиль"
    assert _without_lead_in("ладно, давайте пол пеноплекс 50, стены вату") == "пол пеноплекс 50, стены вату"
    assert detect_language("пеноплекс алайын") == "kk" and detect_language("нужен пеноплекс") == "ru"
    assert deadline_answer("после праздников", date(2026, 12, 25)) == "planning"


async def test_thickness_is_asked_and_a_bare_number_answers(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс", quantity="20 пачек"),
                   make_output("Принял.", intent="buy")]
    assert "Какая толщина нужна?" in ((await say(c, "Нужен пеноплекс, 20 пачек")).reply or "")
    r = await say(c, "давайте 50")
    assert r.fields["product_details"] == "пеноплекс 50 мм" and "толщина" not in (r.reply or "")


async def test_customer_who_does_not_know_the_thickness_goes_on(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс")] * 3
    await say(c, "Нужен пеноплекс")
    r = await say(c, "не знаю, посоветуйте")
    assert r.fields["product_details"] == "пеноплекс, размер уточнит менеджер"
    assert (await say(c, "20 пачек")).fields["product_details"] == "пеноплекс, размер уточнит менеджер"


async def test_amount_does_not_change_the_thickness(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"),
                   make_output("Принял.", intent="buy", product_details="для фундамента, 30 мм", quantity="30 пачек")]
    await say(c, "Нужен пеноплекс 50 мм")
    assert (await say(c, "мне бы 30 пачек, хватит")).fields["product_details"] == "пеноплекс 50 мм"


async def test_question_the_bot_cannot_answer_does_not_stop_the_dialogue(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"),
                   make_output("Не знаю.", intent="consultation", needs_human=True), make_output("Принял.", intent="buy", quantity="20 пачек")]
    await say(c, "Нужен пеноплекс 50 мм")
    r = await say(c, "А бонусная карта у вас действует?")
    assert r.state == "Collecting" and r.handoff_reason is None and (r.reply or "").startswith("Передал вопрос менеджеру.")
    assert "бонусная карта" in c.notifier.sent[-1] and "не ответил" in c.notifier.sent[-1]
    assert (await say(c, "20 пачек")).fields["quantity"] == "20 пачек"


async def test_question_after_the_request_is_accepted_opens_no_new_one(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="20 пачек",
                               city="Караганда", urgency="this_week")]
    await say(c, "Пеноплекс 50 мм, 20 пачек, Караганда, на этой неделе, 87011234567")
    done = await say(c, "Да")
    r = await say(c, "А кто мне позвонит?")
    assert r.conversation_id == done.conversation_id and "after_done" in r.flags and "кто мне позвонит" in c.notifier.sent[-1]


async def test_plain_answers_need_no_model(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")]
    await say(c, "Нужен пеноплекс 50 мм")
    for text, name, value in (("30 пачек", "quantity", "30 пачек"), ("Караганда", "city", "Караганда"), ("к 1 января", "deadline_text", "к 1 января"),
                              ("87011234567", "phone", "+77011234567")):
        r = await say(c, text)
        assert r.fields[name] == value and "fast_answer" in r.flags, (text, r.flags)
    assert len(llm.calls) == 1 and r.state == "Confirming" and "Срок: к 1 января" in (r.reply or "")


async def test_repeated_question_is_shorter(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")] * 2
    await say(c, "Нужен пеноплекс 50 мм")
    assert "Сколько нужно?" in ((await say(c, "для дачи беру")).reply or "")


async def test_number_without_a_unit_is_asked_about(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм"), make_output("Принял.", intent="buy"),
                   make_output("Принял.", intent="buy")]
    await say(c, "Нужен пеноплекс 50 мм")
    r = await say(c, "200")
    assert "200 — это листы или м²?" in (r.reply or "")
    r = await say(c, "листов")
    assert r.fields["quantity"] == "200 листов" and "это листы" not in (r.reply or "")


async def test_invoice_does_not_stop_the_request(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="20 пачек"),
                   make_output("Принял.", intent="buy", urgency="today")]
    await say(c, "Нужен пеноплекс 50 мм, 20 пачек, 87011234567")
    r = await say(c, "Нужен договор и счёт на оплату, срочно")
    assert r.state == "Collecting" and (r.reply or "").startswith("Счёт оформит менеджер.") and "договор" in c.notifier.sent[-1]
    assert r.fields["asks_terms"].startswith("Нужен договор") and r.qualification == "WARM"
    assert (await say(c, "Караганда")).fields["city"] == "Караганда"


async def test_product_outside_the_list_is_collected_too(seller: Shop) -> None:
    c, llm = seller
    c.rules.price_list.strict = True
    c.rules.price_list.off_list = [__import__("re").compile("профнастил|рубероид")]
    llm.answers = [make_output("Да.", intent="buy", product_details="профнастил", quantity="20 листов")]
    r = await say(c, "Нужен профнастил, 20 листов")
    assert r.state == "Collecting" and "В прайсе этого нет." in (r.reply or "")
    llm.answers = [make_output("Уточните.", intent="consultation", product_category="waterproofing", product_details="гидроизоляция крыши гаража")]
    r = await say(c, "Старый рубероид потрескался, чем накрыть гараж?", chat="u2")
    assert "В прайсе этого нет." not in (r.reply or "") and r.state == "Collecting"


async def test_name_corrected_at_the_confirmation(seller: Shop) -> None:
    c, llm = seller
    c.rules.ask_name = True
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="20 пачек", city="Караганда",
                               urgency="this_week", name="Марат"), make_output("Хорошо.", intent="buy")]
    assert (await say(c, "Марат, пеноплекс 50 мм, 20 пачек, Караганда, на этой неделе, 87011234567")).state == "Confirming"
    r = await say(c, "Виктор")
    assert r.fields["name"] == "Виктор" and r.state == "Confirming"


async def test_fire_class_is_not_a_thickness_and_the_product_can_be_changed(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Да.", intent="buy", product_category="xps", product_details="пеноплекс")] * 2 + [
        make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс")]
    await say(c, "Пеноплекс на фасад можно?")
    assert (await say(c, "Г4 же вроде?")).fields["product_details"] == "пеноплекс"
    r = await say(c, "Понял. Тогда минвату под фасад, 100 мм")
    assert r.fields["product_category"] == "stone_wool" and r.fields["product_details"] == "минвата под фасад, 100 мм"


async def test_question_does_not_become_the_description(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Уточнит менеджер.", intent="consultation", product_category="xps",
                               product_details="пеноплекс между ними какой нужен, 30 или 50?")]
    r = await say(c, "пеноплекс между ними какой нужен, 30 или 50?")
    assert r.fields["product_details"] == "Пеноплекс" and "Какая толщина нужна?" in (r.reply or "")


async def test_sheets_counted_by_layer_are_not_millimetres(seller: Shop) -> None:
    c, llm = seller
    c.rules.details_need["roll_roofing"] = {"pattern": "экп|эпп", "amount": r"\d+\s*(?:экп|эпп)", "ru": "Какой слой?"}
    c.rules.categories.setdefault("roll_roofing", "Рулонные")
    c.rules.category_keywords["roll_roofing"] = ["техноэласт"]
    llm.answers = [make_output("Принял.", intent="buy", product_category="roll_roofing", product_details="Техноэласт 50 мм ЭКП и 50 мм ЭПП")]
    r = await say(c, "давайте техноэласт, 50 экп и 50 эпп")
    assert (r.fields["product_details"], r.fields["quantity"]) == ("Техноэласт ЭКП и ЭПП", "50 экп, 50 эпп")


async def test_request_is_not_called_accepted_before_the_customer_confirms(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="20 пачек",
                               city="Караганда", urgency="this_week"),
                   make_output("Спасибо, заявка принята и менеджер свяжется с вами. Клей подходит для плит.", intent="buy")]
    assert (await say(c, "Пеноплекс 50 мм, 20 пачек, Караганда, на этой неделе, 87011234567")).state == "Confirming"
    r = await say(c, "и клей под него нужен?")
    assert "принята" not in (r.reply or "") and r.state == "Confirming"
    assert (await say(c, "ясно, спасибо, до свидания")).state == "Done"


async def test_when_will_they_call_is_answered_once_after_the_handoff(seller: Shop) -> None:
    c, _ = seller
    c.rules.messages["handoff_wait"] = "Менеджер свяжется в рабочее время."
    await say(c, "Позовите менеджера")
    assert (await say(c, "когда мне ответят?")).reply == "Менеджер свяжется в рабочее время."
    assert (await say(c, "ну когда позвоните?")).reply is None


async def test_cancelled_request_is_closed_and_the_manager_is_told(seller: Shop) -> None:
    c, llm = seller
    c.rules.messages["cancelled"] = "Хорошо, заявку оформлять не буду."
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="20 пачек",
                               city="Караганда", urgency="this_week")]
    assert (await say(c, "Пеноплекс 50 мм, 20 пачек, Караганда, на этой неделе, 87011234567")).state == "Confirming"
    r = await say(c, "ой, отмените, пожалуйста, муж уже купил")
    assert r.state == "Closed" and r.reply == "Хорошо, заявку оформлять не буду." and r.qualification == "COLD"
    assert "отказался" in c.notifier.sent[-1] and "отказался" in r.fields["asks_terms"]
    assert (await say(c, "точно отменили? мне не будут звонить?")).reply == "Хорошо, заявку оформлять не буду."
    for text in ("передумал, давайте 100 мм", "не отменяйте заявку", "ничего не нужно менять", "а отменить можно?", "да, больше ничего не нужно", "больше ничего не надо", "сами нашли ваш номер в интернете"):
        assert not c.engine._cancels(text, r.fields), text


@pytest.mark.parametrize(("text", "expected"), [
    ("Сәуір айында", "planning"), ("бир айдан кейин", "planning"), ("нужно в ближайшие два дня", "this_week"), ("Техноэласт керек, Қарағандыға, 25 қаңтарға дейін, Дәурен", "planning"), ("Көктемде, қар кеткен соң", "planning"), ("жұмаға дейін", "this_week"), ("ертен немесе бурсикуни", "this_week"), ("на выходных", "this_week"),
    ("к концу недели", "this_week"), ("на понедельник", "this_week"), ("до конца месяца", "this_week"), ("в субботу уже брали", "")])
def test_deadlines_in_everyday_words(text: str, expected: str) -> None:
    assert deadline_in(text, date(2026, 12, 25)) == expected


async def test_name_is_taken_only_as_the_customer_wrote_it(seller: Shop) -> None:
    c, llm = seller
    c.rules.ask_name = True
    llm.answers = [make_output("Түсіндім.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", name="Аяз")]
    assert not (await say(c, "Пеноплекс 50 мм аязға шыдай ма?")).fields.get("name")


async def test_cut_phone_is_noticed_at_any_question(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")] * 2
    await say(c, "Нужен пеноплекс 50 мм")
    assert "phone_incomplete" in (await say(c, "8 701 123 45 6")).flags


async def test_products_added_one_by_one(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="20 пачек"),
                   make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм, минвата 100 мм", quantity="10 пачек")]
    await say(c, "Нужен пеноплекс 50 мм, 20 пачек")
    r = await say(c, "и минвата 100 мм 10 пачек")
    assert r.fields["product_details"] == "пеноплекс 50 мм, минвата 100 мм" and r.fields["quantity"] == "20 пачек; 10 пачек"


async def test_yes_with_the_same_amount_confirms(seller: Shop) -> None:
    c, llm = seller
    card = {"intent": "buy", "product_category": "xps", "product_details": "пеноплекс 50 мм", "quantity": "12 пачек", "city": "Караганда",
            "urgency": "this_week"}
    llm.answers = [make_output("Принял.", **card), make_output("Принял.", **card)]
    await say(c, "Пеноплекс 50 мм, 12 пачек, Караганда, на этой неделе, 87011234567")
    assert (await say(c, "да, 12 пачек")).state == "Done"


def test_price_of_a_sheet_is_counted_from_the_price_list() -> None:
    from leadagent.core.rules import PriceItem, per_unit_prices
    item = PriceItem(name="Пеноплекс 50 мм", unit="м³", price=40000, pack="10 плит, 0,3 м³, 6 м²")
    assert per_unit_prices(item) == ["По этой цене: плита ≈ 1 200 ₸, упаковка ≈ 12 000 ₸, 1 м² ≈ 2 000 ₸."]
    assert per_unit_prices(PriceItem(name="Мастика", unit="шт", price=9000, pack="20 кг")) == []


@pytest.mark.parametrize(("text", "expected"), [
    ("сколько упаковок надо на 75 квадратов?", "выходит упаковок: 13 (130 плит)"), ("сколько листов на 6 м2", "упаковок: 1 (10 плит)"),
    ("маған 100 шаршы метрге қанша қаптама керек?", "17 қаптама"), ("75 квадратов", ""), ("сколько стоит лист?", "")])
def test_packs_for_an_area(text: str, expected: str) -> None:
    from leadagent.core.rules import PriceItem, packs_for_area
    item = PriceItem(name="Пеноплекс 50 мм", unit="м³", price=40000, pack="10 плит, 0,3 м³, 6 м²")
    said = packs_for_area(item, text, kk="қанша" in text)
    assert (expected in said) if expected else said == ""


@pytest.mark.parametrize("text", ["на следующей неделе", "келесі аптада", "на следуюшей неделе"])
async def test_next_week_is_not_this_week(seller: Shop, text: str) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="20 пачек", city="Караганда")] * 2
    await say(c, "Пеноплекс 50 мм, 20 пачек, Караганда")
    assert (await say(c, text)).fields["urgency"] == "planning"


async def test_second_product_in_the_answer_about_the_amount(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")] * 2
    await say(c, "Нужен пеноплекс 50 мм")
    r = await say(c, "15 пачек и минвата 2 пачки")
    assert r.fields["product_details"] == "пеноплекс 50 мм; минвата" and r.fields["product_category"] == "xps"


async def test_chosen_product_stays_on_the_next_turns(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Да.", intent="buy", product_category="xps", product_details="пеноплекс")] * 2 + [
        make_output("Принял.", intent="buy", product_category="stone_wool", product_details="минвата 100 мм"),
        make_output("Принял.", intent="buy", product_category="xps", product_details="минвата 100 мм", city="Темиртау")]
    await say(c, "Нужен пеноплекс, экструдированный XPS")
    await say(c, "пеноплекс, он не горит?")
    await say(c, "Тогда минвата 100 мм")
    assert (await say(c, "Темиртау, для гаража")).fields["product_category"] == "stone_wool"


async def test_two_layers_are_not_an_amount(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="2 слоя"),
                   make_output("Принял.", intent="buy")]
    assert not (await say(c, "Пеноплекс 50 мм в 2 слоя")).fields.get("quantity")
    assert (await say(c, "комната двадцать кухня и зал ещё короче шестьдесят квадратов")).fields["quantity"] == "60 м2"


async def test_kazakh_question_without_a_prepared_answer_goes_to_the_manager(seller: Shop) -> None:
    c, llm = seller
    c.rules.kazakh_free_text = False
    c.rules.messages["question_passed_kk"] = "Сұрағыңызды менеджерге бердім."
    llm.answers = [make_output("Гараждың төбесін сұйықтықтармен жабуға болмайды.", intent="consultation")]
    r = await say(c, "Балам, қарлы жерде төзе ме, қанша жыл шыдайды?")
    assert "сұйықтық" not in (r.reply or "") and (r.reply or "").startswith("Сұрағыңызды менеджерге бердім.") and "question_to_manager" in r.flags


async def test_density_is_not_the_amount(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")] * 3
    await say(c, "Нужен пеноплекс 50 мм")
    assert not (await say(c, "плотность 150")).fields.get("quantity")
    await say(c, "150")
    assert (await say(c, "500 квадратов")).fields["quantity"] == "500 квадратов"


async def test_small_talk_is_not_answered_with_one_sentence(seller: Shop) -> None:
    c, llm = seller
    c.rules.messages |= {"not_a_lead": "Спасибо, получили.", "off_topic": "Помогаю с заявками.", "small_talk": "Что нужно по материалам?"}
    llm.answers = [make_output("Ха-ха.", intent="other")] * 4
    said = [(await say(c, text)).reply for text in ("анекдот расскажи", "а погода как?", "скучно", "ну и ладно")]
    assert said == ["Помогаю с заявками.", "Что нужно по материалам?", "Спасибо, получили.", "Помогаю с заявками."]


def test_number_to_call_is_taken_from_two() -> None:
    from leadagent.core.textutil import find_phone
    assert find_phone("мой номер 87011112233, но звоните брату: 87012223344") == "+77012223344"
    assert find_phone("87011112233 или 87012223344") == "+77011112233"
    assert find_phone("звоните 87011112233") == "+77011112233"


async def test_customer_may_keep_his_name(seller: Shop) -> None:
    c, llm = seller
    c.rules.ask_name, c.rules.required_fields = True, [*c.rules.required_fields, "name"]
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="20 пачек",
                               city="Караганда", urgency="this_week"), make_output("Понял, тогда просто Иван Иванович.", intent="buy", name="Иван")]
    await say(c, "Пеноплекс 50 мм, 20 пачек, Караганда, на этой неделе, 87011234567")
    r = await say(c, "а имя зачем? не скажу")
    assert r.state == "Confirming" and (r.reply or "").startswith("Хорошо, можно и без имени.") and "Иван" not in (r.reply or "")


async def test_service_word_is_not_a_corrected_name(seller: Shop) -> None:
    c, llm = seller
    c.rules.ask_name = True
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="20 пачек", city="Караганда",
                               urgency="this_week", name="Марат"), make_output("Хорошо.", intent="buy")]
    await say(c, "Марат, пеноплекс 50 мм, 20 пачек, Караганда, на этой неделе, 87011234567")
    assert (await say(c, "Самовывоз")).fields["name"] == "Марат"
    assert not any(c.rules.name_in_answer(w) for w in ("Доставка", "Завтра", "Счёт", "Скидка", "Наличными", "Ладно", "Не важно, Асель"))
    assert c.rules.name_in_answer("Асель, не важно") == "Асель"


async def test_known_phone_is_not_asked_at_the_handoff(seller: Shop) -> None:
    c, llm = seller
    c.rules.messages |= {"handoff_customer_request": "Передал. Напишите номер.", "handoff_customer_request_called": "Передал, он позвонит."}
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")] * 2
    await say(c, "Нужен пеноплекс 50 мм, 87011234567")
    assert (await say(c, "Позовите менеджера")).reply == "Передал, он позвонит."
    assert (await say(c, "Позовите менеджера", chat="u2")).reply == "Передал. Напишите номер."


async def test_budget_in_words_short_city_and_corrected_amount(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 20 мм", budget="45000"),
                   make_output("Принял.", intent="buy", quantity="толщина 80 мм"), make_output("Принял.", intent="buy", quantity="40 рулонов"),
                   make_output("Принял.", intent="buy", city="Шу каласы")]
    assert (await say(c, "Пеноплекс 20 мм, хотелось бы уложиться в 45 тысяч тенге")).fields["budget"] == "45000"
    assert not (await say(c, "толщина 80 мм")).fields.get("quantity")
    assert (await say(c, "сорок рулонов... точнее сорок два, пересчитал")).fields["quantity"] == "42 рулонов"
    assert (await say(c, "Шу каласы")).fields["city"] == "Шу"


@pytest.mark.parametrize("text", ["все верна", "всё правильно записали", "бари дурыс", "да, верны"])
def test_more_ways_to_say_yes(text: str) -> None:
    from tests.unit.test_dialogue_fixes import RULES
    assert RULES.confirmation(text) is True


@pytest.mark.parametrize(("text", "expected"), [("30 парақ", "30 парақ"), ("20 тақта керек", "20 тақта"), ("12 текше метр", "12 текше метр"), ("40 парағы", "40 парағы")])
def test_kazakh_units(text: str, expected: str) -> None:
    from tests.unit.test_dialogue_fixes import RULES
    assert RULES.quantity_in(text) == expected


async def test_same_as_last_time(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="20 пачек", city="Караганда",
                               urgency="this_week"), make_output("Понял.", intent="buy"), make_output("Понял.", intent="buy", quantity="30 пачек")]
    await say(c, "Пеноплекс 50 мм, 20 пачек, Караганда, на этой неделе, 87011234567")
    assert (await say(c, "Да")).state == "Done"
    r = await say(c, "Нужно то же самое, что в прошлый раз")
    assert r.fields["product_details"] == "пеноплекс 50 мм" and r.fields["city"] == "Караганда" and not r.fields.get("quantity")
    assert (r.reply or "").startswith("В прошлой заявке здесь было: пеноплекс 50 мм, 20 пачек, Караганда.") and "?" in (r.reply or "")
    assert (await say(c, "30 пачек")).fields["quantity"] == "30 пачек"


async def test_same_as_last_time_without_a_last_time(seller: Shop) -> None:
    c, llm = seller
    llm.answers = [make_output("Понял.", intent="buy")]
    r = await say(c, "мне то же самое что в прошлый раз", chat="new")
    assert (r.reply or "").startswith("Прошлую заявку в этом чате не вижу") and "?" in (r.reply or "")
