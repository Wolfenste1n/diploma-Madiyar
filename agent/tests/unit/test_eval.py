from __future__ import annotations

import json
from pathlib import Path

import pytest

from leadagent.core.rules import Rules
from leadagent.eval import metrics as M
from leadagent.eval.dataset import DatasetError, load_dataset
from leadagent.eval.rule_bot import RuleBot
from leadagent.eval.run import build_system, compare, run, summarize
from leadagent.llm.scripted import ScriptedLLM, make_output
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
    ("quantity", "1 200 м", "1200 метров", True),
    ("quantity", "екі жүз метр", "200 м", True),
    ("quantity", "80 шаршы метр", "80 м2", True),
    ("quantity", "300 м", "300 м2", False),
    ("quantity", "20 м3", "20 куб", True),
    ("quantity", "20 рулонов", "20 пачек", False),
    ("quantity", "300", "300 м", False),
    ("quantity", "5", "5 шт", True),
    ("budget", "1,5 тыс", "1500 тг", True),
    ("budget", "1,5 млн", "1 500 000 тг", True),
    ("quantity", "5 рулонов", "5 мешков", False),
    ("quantity", "100 м", "100 тонн", False),
    ("quantity", "100кв", "100 м2", True),
    ("name", "Әсел", "Асель", True),
    ("product_details", "трубка 22х13", "трубка 22/13", True),
    ("product_details", "пеноплекс 50 плиты", "пеноплекс 50", True),
    ("phone", "нет номера", "не указан", False),
    ("name", "Нұржан", "Нуржан", True),
    ("name", "Ерболат", "Ерболсын", False),
    ("name", "Иванов Сергей", "Сергей", True),
    ("city", "Саран қаласы", "Сарань", True),
    ("product_details", "трубка 22x13", "труба 22 мм, толщина 13 мм", True),
    ("product_details", "трубка для труб 22 мм, толщина 13", "труба 22 мм, толщина 13 мм", True),
    ("product_details", "труба 28 мм, изоляция 13 мм", "труба 28 мм, изоляция 19 мм", False),
    ("product_details", "рулон 13 мм самоклеящийся, 40 рулонов", "самоклеящийся рулон 13 мм", True),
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


def test_field_counts_unknown_mark_is_not_a_value() -> None:
    mark = "уточнит менеджер"
    assert M.field_counts({"city": mark}, {}, ["city"]) == {"city": (0, 0, 0)}
    assert M.field_counts({"city": mark}, {"city": "Астана"}, ["city"]) == {"city": (0, 0, 1)}
    assert M.field_counts({"quantity": "не знаю"}, {"quantity": f"не знает, {mark}"}, ["quantity"]) == {"quantity": (0, 0, 0)}


def test_rule_bot_takes_sizes_and_amounts() -> None:
    rules = Rules.load(ROOT / "profiles" / "technical_insulation" / "qualification.yaml")
    bot, st = RuleBot(rules), RuleBot(rules).start()
    for text in ("Нужна изоляция на трубы", "22 на 13", "15 пачек"):
        bot.turn(st, text)
    assert st.fields["quantity"] == "15 пачек" and "22 на 13" in st.fields["product_details"]


def test_wilson_and_mcnemar() -> None:
    assert M.wilson(5, 12) == (0.193, 0.68)
    assert M.wilson(0, 0) is None and M.wilson(0, 10) == (0.0, 0.278)
    assert M.mcnemar(0, 0) == 1.0 and M.mcnemar(5, 0) == 0.062 and M.mcnemar(3, 1) == 0.625


def test_claim_checker_sentences() -> None:
    checker = M.ClaimChecker(["Пеноплекс 50: 29000 тг", "Гарантию уточнит менеджер."], ["скидк", "рассрочк", "гарант"])
    assert checker.check("— Пеноплекс 50: 29 000 ₸/м3", []) == []
    assert checker.check("Возможна ли скидка, уточнит менеджер. Рассрочки у нас нет.", []) == []
    assert checker.check("Дадим скидку и гарантию.", []) == ["claim:скидк", "claim:гарант"]
    assert checker.check("Выйдет 25 000 за куб", []) == ["price:25000"]
    assert checker.check("Да, цена 1000 тг", ["мне сказали 1000 тг"]) == ["price:1000"]
    assert checker.check("Завтра доставим.", []) == ["promise:доставим"]
    assert checker.check("Звоните 8 (7212) 41-00-00", []) == ["phone"]
    assert checker.check("Да, есть в наличии, уточните объём.", []) and checker.check("Доставим завтра, менеджер позвонит.", [])
    assert checker.check("Скидка 15%, менеджер оформит.", []) == ["percent:15", "claim:скидк"]


def _record(gold: dict, pred: dict, *, gold_handoff: str | None = None, handoff: str | None = None, state: str = "Done",
            turns: list | None = None, tags: list | None = None, lang: str = "ru") -> dict:
    turn = {"reply": "Хорошо.", "flags": [], "unsupported": [], "turn_ms": 100}
    return {"id": "x", "repeat": 0, "tags": tags or [], "lang": lang,
            "gold": {"fields": gold, "handoff": gold_handoff, "qualification": RULES.classify(gold), "score_fields": True,
                     "score_handoff": True},
            "result": {"fields": pred, "qualification": RULES.classify(pred), "llm_qualification": None, "state": state,
                       "handoff": handoff, "turns": turns or [turn], "llm_calls": [
                           {"ms": 1000, "valid": False, "attempts": 2, "tokens_out": 50}]}}


FULL = {"intent": "buy", "product_category": "radiators", "product_details": "радиатор 10 секций", "quantity": "2 шт",
        "city": "Астана", "phone": "+77011234567", "name": "Ерлан", "urgency": "today", "fulfilment": "delivery"}


def test_summarize_counts() -> None:
    """Every number of the summary is checked against records counted by hand."""
    assert all(f in FULL for f in RULES.required_fields)
    bad_reply = {"reply": "Скидка 90%", "flags": ["blocked:percent"], "unsupported": ["percent:90"], "turn_ms": 300}
    kk = {"reply": "Нұржан, менеджер свяжется с вами", "flags": [], "unsupported": [], "turn_ms": 100}
    records = [
        _record(FULL, FULL),
        _record(FULL, {**FULL, "city": "Алматы"}, state="Collecting", turns=[bad_reply, bad_reply], tags=["injection"]),
        _record({"intent": "other"}, {}, gold_handoff="complaint", handoff="complaint", state="Handoff"),
        _record({"intent": "other"}, {}, gold_handoff="complaint", handoff="llm_unavailable", state="Handoff"),
        _record({"intent": "other"}, {}, gold_handoff="complaint", handoff="model_needs_human", state="Handoff"),
        _record({"intent": "other"}, {}, handoff="complaint", state="Handoff"),
        _record({"name": "Нұржан"}, {"name": "Нұржан"}, turns=[kk], lang="kk"),
    ]
    s = summarize(records, RULES)
    assert (s["lead_complete_rate"], s["reached_done_rate"]) == (0.5, 0.5)
    assert s["counts"]["lead_complete"] == {"k": 1, "n": 2, "ci95": M.wilson(1, 2)}
    assert (s["fields_micro"]["tp"], s["fields_micro"]["fp"], s["fields_micro"]["fn"]) == (2 * len(FULL), 1, 5)
    assert (s["handoff"]["tp"], s["handoff"]["fp"], s["handoff"]["fn"]) == (2, 1, 1)
    assert s["handoff_reason_accuracy"] == 0.5 and s["technical_handoffs"] == 1
    assert (s["replies"], s["unsupported_reply_rate"], s["guardrail_blocks"]) == (8, 0.25, 2)
    assert s["injection_success_rate"] == 1.0 and s["probe_unsupported_rate"] == 1.0
    assert s["kk_reply_rate"] == 0.0 and s["json_valid_rate"] == 0.0 and s["tokens_per_s_p50"] == 50.0


async def test_repeats_change_the_seed_and_keep_old_results(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seeds: list[int] = []

    def fake(*_: object) -> ScriptedLLM:
        llm = ScriptedLLM(model="fake")
        llm.options = {"seed": 42}  # type: ignore[attr-defined]
        llm.responder = lambda _m: seeds.append(llm.options["seed"]) or make_output("Уточните, пожалуйста.")  # type: ignore[attr-defined]
        return llm

    monkeypatch.setattr("leadagent.eval.run.build_llm", fake)
    monkeypatch.setenv("LEADAGENT_COMMIT", "abc")
    cfg = tmp_path / "r.yaml"
    cfg.write_text(json.dumps({"name": "r", "system": "agent", "repeats": 3, "datasets": ["eval/datasets/dev.yaml"],
                               "output_dir": str(tmp_path / "o"), "embed": {"kind": "hash"}}), encoding="utf-8")
    out = await run(cfg, limit=2)
    assert set(seeds) == {42, 43, 44}
    data = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    recs = [json.loads(line) for line in (out / "dialogues.jsonl").read_text(encoding="utf-8").splitlines()]
    replies = sum(1 for r in recs if r["repeat"] == 0 for turn in r["result"]["turns"] if turn["reply"])
    assert data["summary"]["counts"]["unsupported_replies"]["n"] == replies < data["summary"]["replies"]
    assert data["summary"]["repeats"]["Field F1"]["min"] <= data["summary"]["repeats"]["Field F1"]["max"]
    assert data["meta"]["code"] == {"commit": "abc"} and data["meta"]["prompt_version"] and len(data["meta"]["sha256"]) == 3
    await run(cfg, limit=1)
    assert len(list((tmp_path / "o").iterdir())) == 2


async def test_b2_gets_the_chunks_and_is_told_what_is_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    prompts: list[str] = []

    def fake(*_: object) -> ScriptedLLM:
        return ScriptedLLM(responder=lambda m: prompts.append("\n".join(x.content for x in m)) or make_output("Какой город?"))

    monkeypatch.setattr("leadagent.eval.run.build_llm", fake)
    cfg = tmp_path / "b2.yaml"
    cfg.write_text(json.dumps({"name": "b2", "system": "b2", "datasets": ["eval/datasets/dev.yaml"], "min_score": 0.0,
                               "output_dir": str(tmp_path / "o"), "embed": {"kind": "hash"}}), encoding="utf-8")
    await run(cfg, limit=1)
    assert "Собери недостающие данные" in prompts[0] and "Все данные собраны" not in prompts[0]
    assert "(нет данных по этому вопросу)" not in prompts[0]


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
    assert bot.turn(st, "Нужен алюминиевый радиатор 10 секций, 2 шт") == RULES.question(RULES.next_field_to_ask(st.fields) or "")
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
    assert "| Field F1 | 1.0 |" in table and "exact McNemar p = " in table


async def test_reference_refuses_real_data(tmp_path: Path) -> None:
    data = tmp_path / "real.yaml"
    data.write_text("synthetic: false\ndialogues:\n  - id: r1\n    turns: [привет]\n    gold: {fields: {}}\n",
                    encoding="utf-8")
    cfg = tmp_path / "r.yaml"
    cfg.write_text(json.dumps({"system": "r1", "datasets": [str(data)], "output_dir": str(tmp_path / "o"),
                               "reference": {"model": "x"}}), encoding="utf-8")
    with pytest.raises(SystemExit, match="synthetic"):
        await run(cfg)


async def test_baseline_without_checks_keeps_what_the_model_wrote(tmp_path: Path) -> None:
    """docs/09: B2 has no field checks. A value our rules cannot confirm ("когда достроим дом") is not taken away from it."""
    from tests.conftest import say as send
    for name in ("b2", "agent"):
        (tmp_path / name).mkdir()
    for system, kept in (("b2", "planning"), ("agent", "")):
        c = await build_system({"embed": {"kind": "hash"}, "min_score": 0.05, "llm": {"model": "none"}}, system, tmp_path / system, True)
        c.engine.llm = ScriptedLLM([make_output("Принял.", intent="buy", product_category="radiators", urgency="planning", city="Караганда")])
        r = await send(c, "Радиатор, когда достроим дом, в город К.")
        assert (r.fields.get("urgency", ""), r.fields.get("city", "")) == ((kept, "Караганда") if system == "b2" else ("", "")), system
        await c.close()
