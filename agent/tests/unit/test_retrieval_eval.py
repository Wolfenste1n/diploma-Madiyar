"""Experiment E3: the numbers of the search are counted right, and the set of questions fits the example knowledge bases."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from leadagent.eval.retrieval import Found, report_md, run, summary
from leadagent.retrieval.embed import HashEmbedder
from leadagent.retrieval.ingest import IngestReport, load_sources

ROOT = Path(__file__).resolve().parents[2]
QUESTIONS = ROOT / "eval" / "datasets" / "retrieval_questions.yaml"


def test_top_k_and_threshold() -> None:
    found = [Found("a", "ru", True, 1, 0.7, [0.7, 0.4, 0.3], 0.1), Found("b", "kk", True, 4, 0.42, [0.6, 0.5, 0.45, 0.42], 0.1),
             Found("c", "ru", True, None, None, [0.5, 0.4], 0.1), Found("d", "ru", False, None, None, [0.38, 0.2], 0.1)]
    s = summary(found)
    row = {(g["top_k"], g["threshold"]): g for g in s["grid"]}
    assert row[(3, 0.35)]["right_given"]["k"] == 1 and row[(5, 0.35)]["right_given"]["k"] == 2
    assert row[(5, 0.45)]["right_given"]["k"] == 1           # the right fragment of "b" is below the threshold
    assert row[(3, 0.35)]["nothing_given_when_no_answer"] == {"k": 0, "n": 1}
    assert row[(3, 0.4)]["nothing_given_when_no_answer"] == {"k": 1, "n": 1}
    assert s["mrr"] == round((1 + 0.25) / 3, 3) and s["by_language"]["kk"]["3"]["k"] == 0
    assert "| 3 | 0.35 | 1 of 3 |" in report_md(s)


@pytest.mark.parametrize("base", yaml.safe_load(QUESTIONS.read_text(encoding="utf-8"))["bases"], ids=lambda b: b["kb"])
def test_every_expected_fragment_exists(base: dict) -> None:  # type: ignore[type-arg]
    docs = load_sources(ROOT / base["kb"], {}, IngestReport(ok=False))
    texts = [d.text.lower() for d in docs]
    for item in base["questions"]:
        for part in item["expect"]:
            assert any(part.lower() in t for t in texts), (item["q"], part)
    assert len({i["q"] for i in base["questions"]}) == len(base["questions"])


async def test_run_writes_the_report(tmp_path: Path) -> None:
    s = await run(QUESTIONS, ROOT, HashEmbedder(), tmp_path)
    assert s["questions"] > 80 and s["without_an_answer"] >= 20
    assert len(json.loads((tmp_path / "retrieval.json").read_text())["questions"]) == s["questions"] + s["without_an_answer"]
