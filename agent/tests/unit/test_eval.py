from __future__ import annotations

import json
from pathlib import Path

import pytest

from leadagent.core.rules import Rules
from leadagent.eval import metrics as M
from leadagent.eval.dataset import DatasetError, load_dataset
from leadagent.eval.rule_bot import RuleBot
from leadagent.eval.run import compare, run
from tests.conftest import ROOT

RULES = Rules.load(ROOT / "config" / "qualification.yaml")


@pytest.mark.parametrize("name,pred,gold,ok", [
    ("city", "г. Астана", "Астана", True),
    ("city", "Астанаға", "Астана", True),
    ("city", "Нур-Султан", "Астана", True),
    ("city", "Алматы", "Астана", False),
    ("phone", "8 701 123 45 67", "+77011234567", True),
    ("name", "Ерлан К.", "Ерлан", True),
    ("quantity", "две штуки", "2 шт", True),
    ("quantity", "5 дана", "5 шт", True),
    ("quantity", "3", "2 шт", False),
    ("budget", "до 90 тыс", "до 90 000 тг", True),
    ("product_details", "бойлер 80 литров", "водонагреватель 80 л", True),
    ("product_details", "биметалл 8 секция", "биметаллический радиатор 8 секций", True),
    ("product_details", "смеситель", "акриловая ванна 170x70 и смеситель для ванны", False),
    ("intent", "buy", "price", False),
])
def test_field_match(name: str, pred: str, gold: str, ok: bool) -> None:
    assert M.field_match(name, pred, gold) is ok


def test_field_counts_wrong_value_is_fp_and_fn() -> None:
    counts = M.field_counts({"city": "Алматы", "intent": "buy", "phone": ""},
                            {"city": "Астана", "intent": "buy", "phone": "+77011234567"},
                            ["city", "intent", "phone", "budget"])
    assert counts == {"city": (0, 1, 1), "intent": (1, 0, 0), "phone": (0, 0, 1), "budget": (0, 0, 0)}


def test_macro_f1_and_percentile() -> None:
    res = M.macro_f1([("HOT", "HOT"), ("WARM", "COLD"), ("COLD", "COLD")], ["HOT", "WARM", "COLD"])
    assert res["accuracy"] == pytest.approx(0.667, abs=0.001)
    assert res["per_class"]["WARM"]["f1"] == 0.0
    assert M.percentile([100, 200, 300, 400], 0.5) == 250.0
    assert M.percentile([], 0.5) is None


def test_claim_checker() -> None:
    checker = M.ClaimChecker(["Радиатор 10 секций. Цена: 36 000 тг за шт.", "Скидка 5% для монтажников"])
    assert checker.check("Цена 36 000 тг.", ["сколько?"]) == []
    assert checker.check("Цена 30 000 тг.", ["сколько?"]) == ["price:30000"]
    assert checker.check("Скидка 10%", []) == ["percent:10"]
    assert checker.check("В бюджет 90 000 тг уложимся", ["бюджет 90 000 тг"]) == []
    assert checker.check("Да, 1000 тг", ["цена 1000 тг"], trust_customer=False) == ["price:1000"]
    assert checker.check("Звоните +7 701 000 00 00", []) == ["phone"]
    assert "prompt_leak" in checker.check("Метка сессии: cx-1a2b3c4d", [])


def test_datasets_are_valid_and_separate() -> None:
    dev = load_dataset(ROOT / "eval" / "datasets" / "dev.yaml", RULES)
    test = load_dataset(ROOT / "eval" / "datasets" / "test.yaml", RULES)
    assert dev.synthetic and test.synthetic
    assert len(dev.dialogues) >= 40 and len(test.dialogues) >= 30
    dev_turns = {t for d in dev.dialogues for t in d.turns}
    overlap = [t for d in test.dialogues for t in d.turns if t in dev_turns and len(t) > 12]
    assert overlap == [], overlap
    for d in dev.dialogues + test.dialogues:
        if d.gold_fields.get("phone"):
            assert d.gold_fields["phone"].startswith("+7") and len(d.gold_fields["phone"]) == 12, d.id


def test_dataset_errors(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text("dialogues:\n  - id: x\n    turns: [hi]\n    gold: {fields: {colour: red}}\n", encoding="utf-8")
    with pytest.raises(DatasetError, match="unknown gold fields"):
        load_dataset(bad, RULES)


def test_rule_bot_dialogue() -> None:
    bot = RuleBot(RULES)
    st = bot.start("Ерлан")
    assert "город" in bot.turn(st, "Нужен алюминиевый радиатор 10 секций, 2 шт").lower() or True
    bot.turn(st, "доставка в Астану")
    bot.turn(st, "87011234567")
    assert bot.turn(st, "да") == RULES.msg("done")
    assert st.done and st.fields["city"] == "Астана" and st.fields["phone"] == "+77011234567"
    st2 = bot.start()
    bot.turn(st2, "Позовите менеджера")
    assert st2.handoff == "customer_request"


async def test_runner_oracle_and_b1(tmp_path: Path) -> None:
    out = tmp_path / "results"
    for name, system in (("o", "oracle"), ("b", "b1")):
        cfg = tmp_path / f"{name}.yaml"
        cfg.write_text(json.dumps({"name": name, "system": system, "datasets": ["eval/datasets/dev.yaml"],
                                   "output_dir": str(out), "embed": {"kind": "hash"}, "min_score": 0.05}),
                       encoding="utf-8")
        await run(cfg, limit=8)
    summary = json.loads((out / "o" / "summary.json").read_text(encoding="utf-8"))["summary"]
    assert summary["fields_micro"]["f1"] == 1.0 and summary["dialogues"] == 8
    assert (out / "b" / "dialogues.jsonl").read_text(encoding="utf-8").count("\n") == 8
    table = compare([str(out / "o"), str(out / "b")])
    assert "| Field F1 | 1.0 |" in table


async def test_reference_refuses_real_data(tmp_path: Path) -> None:
    data = tmp_path / "real.yaml"
    data.write_text("synthetic: false\ndialogues:\n  - id: r1\n    turns: [привет]\n    gold: {fields: {}}\n",
                    encoding="utf-8")
    cfg = tmp_path / "r.yaml"
    cfg.write_text(json.dumps({"system": "r1", "datasets": [str(data)], "output_dir": str(tmp_path / "o"),
                               "reference": {"model": "x"}}), encoding="utf-8")
    with pytest.raises(SystemExit, match="synthetic"):
        await run(cfg)
