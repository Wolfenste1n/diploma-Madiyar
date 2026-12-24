from __future__ import annotations

import json

import pytest

from leadagent.core.lead_schema import OutputError, output_schema, parse_model_output
from leadagent.core.rules import Rules
from leadagent.core.state_machine import Event, InvalidTransition, State, can, next_state
from leadagent.llm.scripted import make_output
from tests.conftest import ROOT


@pytest.fixture(scope="module")
def rules() -> Rules:
    return Rules.load(ROOT / "config" / "qualification.yaml")


# ----------------------------------------------------------------------------- state machine


def test_happy_path_transitions() -> None:
    s = next_state(State.NEW, Event.GREETED)
    assert s == State.COLLECTING
    s = next_state(s, Event.FIELD_EXTRACTED)
    s = next_state(s, Event.ALL_REQUIRED_PRESENT)
    assert s == State.CONFIRMING
    assert next_state(s, Event.CONFIRMED) == State.DONE


def test_correction_returns_to_collecting() -> None:
    assert next_state(State.CONFIRMING, Event.CORRECTED) == State.COLLECTING


def test_cannot_confirm_while_collecting() -> None:
    with pytest.raises(InvalidTransition):
        next_state(State.COLLECTING, Event.CONFIRMED)


def test_done_is_final() -> None:
    for event in Event:  # only a call for a person takes the chat out of Done, and it returns there
        assert can(State.DONE, event) is (event == Event.CALLED_AFTER_DONE)
    assert next_state(State.HANDOFF, Event.BACK_TO_DONE) == State.DONE


def test_silent_and_release_paths() -> None:
    assert next_state(State.COLLECTING, Event.NO_REPLY) == State.SILENT
    assert next_state(State.SILENT, Event.CUSTOMER_REPLIED) == State.COLLECTING
    assert next_state(State.SILENT, Event.FOLLOWUP_EXPIRED) == State.CLOSED
    assert next_state(State.HANDOFF, Event.MANAGER_RELEASED) == State.COLLECTING


# ----------------------------------------------------------------------------- rules


def test_classification(rules: Rules) -> None:
    hot = {"intent": "buy", "urgency": "today", "phone": "+77011234567", "product_category": "radiators"}
    assert rules.classify(hot) == "HOT"
    assert rules.classify({**hot, "phone": ""}) == "WARM"
    assert rules.classify({"intent": "consultation"}) == "COLD"
    assert rules.classify({}) == "COLD"


def test_missing_and_next_field(rules: Rules) -> None:
    assert rules.next_field_to_ask({}) == "product_category"
    fields = {"intent": "buy", "product_category": "radiators", "product_details": "10 секций"}
    assert rules.next_field_to_ask(fields) == "city"
    assert "phone" in rules.missing_fields(fields)
    full = {**fields, "city": "Астана", "fulfilment": "delivery", "phone": "+77011234567"}
    assert rules.missing_fields(full) == []


@pytest.mark.parametrize("text,reason", [
    ("Позовите менеджера", "customer_request"),
    ("Хочу поговорить с живым человеком", "customer_request"),
    ("Перезвоните мне", "customer_request"),
    ("Это брак, хочу оформить возврат", "complaint"),
    ("Можно рассрочку?", "out_of_scope"),
    ("Нужен радиатор на 10 секций", None),
])
def test_handoff_patterns(rules: Rules, text: str, reason: str | None) -> None:
    assert rules.handoff_reason(text) == reason


@pytest.mark.parametrize("text,answer", [
    ("Да", True), ("да, всё верно", True), ("ок", True), ("иә", True),
    ("Нет, не так", False), ("неверно, нужно 12 секций", False), ("а доставка сколько?", None),
])
def test_confirmation(rules: Rules, text: str, answer: bool | None) -> None:
    assert rules.confirmation(text) is answer


# ----------------------------------------------------------------------------- schema


def test_schema_is_flat_and_complete(rules: Rules) -> None:
    schema = output_schema(list(rules.categories))
    lead = schema["properties"]["lead"]
    assert set(lead["required"]) == set(lead["properties"])
    assert "" in lead["properties"]["product_category"]["enum"]
    for prop in lead["properties"].values():
        assert prop["type"] == "string"


def test_parse_valid_output(rules: Rules) -> None:
    raw = json.dumps(make_output("Здравствуйте!", intent="buy", product_category="radiators"), ensure_ascii=False)
    out = parse_model_output(raw, list(rules.categories))
    assert out.lead.product_category == "radiators"
    assert out.reply == "Здравствуйте!"


def test_parse_accepts_code_fence_and_percent_confidence(rules: Rules) -> None:
    data = make_output("Ок", confidence=85)
    raw = "```json\n" + json.dumps(data, ensure_ascii=False) + "\n```"
    out = parse_model_output(raw, list(rules.categories))
    assert out.confidence == pytest.approx(0.85)


@pytest.mark.parametrize("raw,fragment", [
    ("не json", "no JSON"),
    ("{\"reply\": \"x\"", "no JSON"),
    ("{\"reply\": \"ok\", \"lead\": {}, \"confidence\": \"много\"}", "confidence"),
])
def test_parse_rejects_bad_output(rules: Rules, raw: str, fragment: str) -> None:
    with pytest.raises(OutputError) as exc:
        parse_model_output(raw, list(rules.categories))
    assert fragment in str(exc.value)


def test_parse_rejects_unknown_enum(rules: Rules) -> None:
    raw = json.dumps(make_output("Ок", product_category="spaceships"))
    with pytest.raises(OutputError, match="product_category"):
        parse_model_output(raw, list(rules.categories))


def test_empty_env_values_mean_unset(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from leadagent.config import Settings

    monkeypatch.setenv("BITRIX24_MANAGER_USER_ID", "")
    monkeypatch.setenv("LLM_THINK", "")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "")
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.bitrix24_manager_user_id is None and s.llm_think is None and s.telegram_bot_token is None


def test_grounding_of_extracted_fields() -> None:
    from pathlib import Path

    from leadagent.core.rules import Rules

    r = Rules.load(Path(__file__).resolve().parents[2] / "config" / "qualification.yaml")
    assert r.grounded("urgency", "today", "нужен сегодня")
    assert not r.grounded("urgency", "today", "нужен котёл")
    assert r.grounded("project_type", "house", "для частного дома")
    assert not r.grounded("project_type", "apartment", "радиатор 10 секций")
    assert r.grounded("quantity", "2 шт", "мне нужно пару смесителей")
    assert r.grounded("quantity", "5", "5 дана")
    assert not r.grounded("quantity", "1", "нужен смеситель")
    assert r.grounded("city", "Астана", "доставка в астанаға")
    assert r.grounded("city", "Астана", "привезите на левый берег")
    assert not r.grounded("city", "Алматы", "я в Астане")
    assert r.grounded("fulfilment", "pickup", "сам подъеду")
    assert r.grounded("intent", "buy", "что угодно")  # fields without rules are not checked


async def test_engine_drops_guessed_fields(container, llm) -> None:  # type: ignore[no-untyped-def]
    from leadagent.llm.scripted import make_output
    from tests.conftest import say

    llm.answers = [make_output("Какой радиатор нужен?", intent="buy", product_category="radiators",
                               urgency="today", project_type="apartment", quantity="1", city="Алматы")]
    r = await say(container, "Нужен радиатор")
    assert r.fields["product_category"] == "radiators"
    for f in ("urgency", "project_type", "quantity", "city"):
        assert f not in r.fields or not r.fields[f], f
        assert f"ungrounded:{f}" in r.flags


def test_city_is_not_asked_for_pickup_in_building_profile() -> None:
    rules = Rules.load(ROOT / "profiles" / "building_materials" / "qualification.yaml")
    base = {"intent": "buy", "product_category": "rebar_metal", "product_details": "арматура 12 мм",
            "quantity": "2 тонны", "phone": "+77011234567"}
    assert "city" in rules.missing_fields({**base, "fulfilment": "delivery"})
    assert rules.missing_fields({**base, "fulfilment": "pickup"}) == []
    assert rules.next_field_to_ask({**base, "fulfilment": "pickup"}) is None


def test_price_inclusion_claims_are_blocked_without_evidence() -> None:
    from leadagent.core.guardrails import check_reply

    rules = Rules.load(ROOT / "profiles" / "building_materials" / "qualification.yaml")
    res = check_reply("Доставка манипулятором включена в стоимость.", evidence=["Стоимость доставки считает менеджер."],
                      customer_texts=[], claim_terms=rules.claim_terms, safe_reply="safe")
    assert res.reply == "safe"
    assert any(f.startswith("blocked:unsupported_claim:") for f in res.flags)


def test_manager_rules_from_the_questionnaire() -> None:
    from pathlib import Path

    from leadagent.core.rules import Rules, amount_in
    r = Rules.load(Path(__file__).resolve().parents[2] / "profiles" / "technical_insulation" / "qualification.yaml")
    unknown = r.unknown_value
    # material and size known, volume still counted, phone left -> HOT
    assert r.classify({"intent": "buy", "product_category": "pipe_insulation", "product_details": "трубка 22х13",
                       "quantity": unknown, "phone": "+77010000000"}) == "HOT"
    assert r.classify({"intent": "buy", "product_category": "pipe_insulation", "product_details": "трубка 22х13",
                       "quantity": unknown}) == "WARM"
    # from 100 000 tenge -> HOT
    assert r.classify({"intent": "buy", "product_category": "xps", "budget": "150 тыс", "phone": "+77010000000"}) == "HOT"
    assert r.classify({"intent": "buy", "product_category": "xps", "budget": "50 000 тг", "phone": "+77010000000"}) == "WARM"
    assert amount_in("От 100 000тг") == 100000 and amount_in("1,5 млн") == 1_500_000
    assert r.handoff_class_cap == {"out_of_scope": "WARM"} and r.work_hours.defer_outside
