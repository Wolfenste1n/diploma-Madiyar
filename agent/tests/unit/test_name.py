"""The name of the customer: asked for, not taken from the messenger (ask_name)."""

from __future__ import annotations

import pytest

from leadagent.container import Container
from leadagent.core.rules import Rules
from leadagent.llm.scripted import ScriptedLLM, make_output
from tests.conftest import say
from tests.unit.test_dialogue_fixes import RULES, shop  # noqa: F401

Shop = tuple[Container, ScriptedLLM]
FULL = dict(intent="buy", product_category="xps", product_details="пеноплекс 50 мм", quantity="100 листов", city="Караганда", urgency="this_week")
ORDER = "Нужен пеноплекс 50 мм, 100 листов, Караганда, на этой неделе, 87011234567"


@pytest.fixture
def named(shop: Shop) -> Shop:  # noqa: F811
    shop[0].rules.ask_name = True
    shop[0].rules.required_fields = [*shop[0].rules.required_fields, "name"]
    return shop


@pytest.mark.parametrize(("text", "expected"), [
    ("Асхат", "Асхат"), ("асхат", "Асхат"), ("Меня зовут Асхат", "Асхат"), ("меня зовут Асхат, ТОО Ромашка", "Асхат"), ("Это Иван Петров", "Иван Петров"),
    ("Асхат ТОО Ромашка", "Асхат"), ("Абай", "Абай"), ("Менің атым Әсел", "Әсел"), ("Анна-Мария", "Анна-Мария"), ("можно просто Саша", "Саша"),
    ("Здравствуйте, я Марат", "Марат"), ("Асхат из Караганды", "Асхат"), ("Нұрлан Серікұлы", "Нұрлан Серікұлы"), ("Асхат, 87011234567", "Асхат"),
    ("не важно", ""), ("да", ""), ("нет", ""), ("зачем вам?", ""), ("пеноплекс", ""), ("позовите менеджера", ""), ("спасибо", ""), ("без имени", ""),
    ("нужно ещё сто листов пеноплекса", ""), ("87011234567", ""), ("как угодно", ""), ("ТОО Ромашка", "")])
def test_name_in_answer(text: str, expected: str) -> None:
    assert RULES.name_in_answer(text) == expected


async def test_messenger_name_is_not_used_and_the_bot_asks(named: Shop) -> None:
    c, llm = named
    llm.answers = [make_output("Принял.", **FULL), make_output("Принял.", intent="buy")]
    r = await say(c, ORDER, name="xXx_kiska_777")
    assert r.state == "Collecting" and not r.fields.get("name") and c.rules.question("name") in (r.reply or "")
    r = await say(c, "асхат", name="xXx_kiska_777")
    assert r.state == "Confirming" and r.fields["name"] == "Асхат" and "Имя: Асхат" in (r.reply or "")
    await say(c, "Да", name="xXx_kiska_777")
    card = next(iter(c.crm_sync.crm.leads.values()))  # type: ignore[attr-defined]
    assert card["name"] == "Асхат"


async def test_given_name_is_remembered_for_the_next_request(named: Shop) -> None:
    c, llm = named
    llm.answers = [make_output("Принял.", **FULL), make_output("Принял."), make_output("Принял.", intent="buy", product_category="accessories")]
    await say(c, ORDER)
    await say(c, "Асхат")
    await say(c, "Да")
    r = await say(c, "Нужен праймер")
    assert r.fields.get("name") == "Асхат"


async def test_customer_who_does_not_give_a_name_is_not_kept(named: Shop) -> None:
    c, llm = named
    llm.answers = [make_output("Принял.", **FULL)] + [make_output("Принял.", intent="buy")] * 4
    await say(c, ORDER)
    await say(c, "не важно")
    r = await say(c, "без разницы")
    assert r.state == "Confirming" and r.handoff_reason is None
    await say(c, "Да")
    card = next(iter(c.crm_sync.crm.leads.values()))  # type: ignore[attr-defined]
    assert not card["name"]


async def test_name_given_earlier_is_not_asked(named: Shop) -> None:
    c, llm = named
    llm.answers = [make_output("Принял.", **FULL, name="Асхат")]
    r = await say(c, "Меня зовут Асхат. " + ORDER, name="random")
    assert r.state == "Confirming" and r.fields["name"] == "Асхат"


def test_setting_makes_the_name_required(tmp_path: object) -> None:
    from pathlib import Path

    from tests.conftest import ROOT
    text = (ROOT / "profiles" / "technical_insulation" / "qualification.yaml").read_text(encoding="utf-8")
    path = Path(str(tmp_path)) / "q.yaml"
    path.write_text(text + "\nask_name: true\n", encoding="utf-8")
    rules = Rules.load(path)
    assert rules.ask_name and rules.required_fields[-1] == "name" and "name" not in RULES.required_fields
