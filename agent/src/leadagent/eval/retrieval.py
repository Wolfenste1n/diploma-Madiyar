"""Search in the knowledge base without the language model (experiment E3).

    leadagent eval-retrieval eval/datasets/retrieval_questions.yaml --out docs/results/<folder>

For every number of fragments (top-k) and every similarity threshold: how often the right fragment is given to the model,
and how often something is given although the knowledge base has no answer.
"""

from __future__ import annotations

import json
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from leadagent.core.rules import Rules
from leadagent.eval.metrics import wilson
from leadagent.retrieval.embed import Embedder
from leadagent.retrieval.ingest import ingest
from leadagent.retrieval.store import KnowledgeStore

TOP_K = (1, 3, 5, 8)
THRESHOLDS = (0.0, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6)
DEPTH = 10


@dataclass
class Found:
    q: str
    lang: str
    answerable: bool
    rank: int | None            # place of the right fragment, from 1; None: not among the first ten
    right_score: float | None
    scores: list[float]         # of the first ten fragments
    seconds: float


async def search_all(path: Path, root: Path, embedder: Embedder) -> list[Found]:
    out: list[Found] = []
    for base in yaml.safe_load(path.read_text(encoding="utf-8"))["bases"]:
        store = KnowledgeStore.connect()
        report = await ingest(root / base["kb"], store, embedder, alias="e3", categories=Rules.load(str(root / base["config"])).categories,
                              min_pass_rate=0.0, version="e3")
        if not report.ok or report.collection is None:
            raise RuntimeError(f"{base['kb']}: {report.errors}")
        for item in base["questions"]:
            started = time.perf_counter()
            hits = await store.search(report.collection, (await embedder.embed([item["q"]]))[0], DEPTH)
            spent = time.perf_counter() - started
            right = [i for i, h in enumerate(hits, 1) if any(e.lower() in h.text.lower() for e in item["expect"])]
            out.append(Found(item["q"], item["lang"], bool(item["expect"]), right[0] if right else None,
                             hits[right[0] - 1].score if right else None, [round(h.score, 4) for h in hits], spent))
        await store.close()
    return out


def summary(found: Sequence[Found]) -> dict[str, Any]:
    known = [f for f in found if f.answerable]
    unknown = [f for f in found if not f.answerable]

    def hit(f: Found, k: int, threshold: float) -> bool:
        return f.rank is not None and f.rank <= k and (f.right_score or 0) >= threshold

    def share(rows: Sequence[Found], k: int, threshold: float) -> dict[str, Any]:
        n = sum(hit(f, k, threshold) for f in rows)
        return {"k": n, "n": len(rows), "ci": [round(x, 3) for x in wilson(n, len(rows)) or (0.0, 1.0)]}
    grid = []
    for k in TOP_K:
        for threshold in THRESHOLDS:
            given = [sum(s >= threshold for s in f.scores[:k]) for f in found]
            empty = sum(f.scores[0] < threshold for f in unknown)
            grid.append({"top_k": k, "threshold": threshold, "right_given": share(known, k, threshold),
                         "nothing_given_when_no_answer": {"k": empty, "n": len(unknown)},
                         "fragments_per_question": round(sum(given) / len(given), 2)})
    langs = sorted({f.lang for f in known})
    return {"questions": len(known), "without_an_answer": len(unknown),
            "mrr": round(sum(1 / f.rank for f in known if f.rank) / len(known), 3),
            "by_language": {lang: {str(k): share([f for f in known if f.lang == lang], k, 0.0) for k in TOP_K} for lang in langs},
            "median_seconds": round(sorted(f.seconds for f in found)[len(found) // 2], 3), "grid": grid}


def report_md(s: dict[str, Any]) -> str:
    lines = [f"Questions with an answer: {s['questions']}, without: {s['without_an_answer']}. MRR {s['mrr']}. Median time of a search {s['median_seconds']} s.", "",
             "| Top-k | Threshold | Right fragment given | 95% CI | Nothing given when there is no answer | Fragments per question |", "|---|---|---|---|---|---|"]
    for g in s["grid"]:
        r, e = g["right_given"], g["nothing_given_when_no_answer"]
        lines.append(f"| {g['top_k']} | {g['threshold']} | {r['k']} of {r['n']} | {r['ci'][0]}–{r['ci'][1]} | {e['k']} of {e['n']} | {g['fragments_per_question']} |")
    lines += ["", "| Way of writing | " + " | ".join(f"top-{k}" for k in TOP_K) + " |", "|---" * (len(TOP_K) + 1) + "|"]
    for lang, row in s["by_language"].items():
        lines.append(f"| {lang} | " + " | ".join(f"{row[str(k)]['k']} of {row[str(k)]['n']}" for k in TOP_K) + " |")
    return "\n".join(lines) + "\n"


async def run(path: Path, root: Path, embedder: Embedder, out: Path) -> dict[str, Any]:
    found = await search_all(path, root, embedder)
    s = summary(found)
    out.mkdir(parents=True, exist_ok=True)
    (out / "retrieval.json").write_text(json.dumps({"summary": s, "questions": [f.__dict__ for f in found]}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / "retrieval.md").write_text(report_md(s), encoding="utf-8")
    return s
