#!/usr/bin/env python3
"""Speed and memory benchmark of local models in Ollama (experiment E1, docs/09).

For each model it sends N requests that look like a real agent turn (the real
system prompt, three knowledge-base chunks, the JSON schema) and measures:
  - time to first token (TTFT) and full answer time,
  - prompt processing and generation speed (tokens/s, from Ollama's counters),
  - how much of the model sits in VRAM (from /api/ps; below 100 % means part of
    the model runs on the CPU and everything gets much slower),
  - share of answers that are valid JSON for the schema.

Usage (on the server, Ollama running):
    python scripts/bench_ollama.py --models qwen2.5:3b llama3.2:3b --runs 10
    python scripts/bench_ollama.py --url http://192.168.1.60:11434 --models qwen2.5:7b   # the 3070 PC
Results: eval/results/bench_<host>_<time>.json and a Markdown table on stdout.
"""

from __future__ import annotations

import argparse
import json
import shutil
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from leadagent.core.lead_schema import output_schema, parse_model_output  # noqa: E402
from leadagent.core.prompt import TurnContext, build_messages, new_canary  # noqa: E402
from leadagent.core.rules import Rules  # noqa: E402
from leadagent.retrieval.store import Chunk  # noqa: E402

QUESTIONS = [
    "Здравствуйте, нужен алюминиевый радиатор на 10 секций, сколько стоит?",
    "Есть газовый котёл 24 кВт? Доставка в Косшы возможна?",
    "Сәлеметсіз бе, 80 литрлік су жылытқыш бар ма?",
    "Нужна труба ппр 25 мм, 100 метров, и уголки 20 штук",
    "Хочу смеситель для кухни, заберу сам сегодня, 87011234567",
]
CHUNKS = [
    Chunk(id="product:RAD-AL-500-10", score=0.8, payload={"kind": "product"},
          text="Радиатор алюминиевый 500/80, 10 секций. Категория: Радиаторы отопления. Цена: 36 000 тг за шт. "
               "Наличие: в наличии. Артикул: RAD-AL-500-10."),
    Chunk(id="product:BOIL-GAS-24", score=0.6, payload={"kind": "product"},
          text="Газовый настенный котёл 24 кВт двухконтурный. Категория: Котлы. Цена: 389 000 тг за шт. Наличие: в наличии."),
    Chunk(id="faq:1", score=0.5, payload={"kind": "faq"},
          text="Есть ли доставка? Да, доставляем по Астане и Акмолинской области. Стоимость рассчитывает менеджер."),
]


def gpu_info() -> str:
    if not shutil.which("nvidia-smi"):
        return ""
    out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.used,memory.total", "--format=csv,noheader"],
                         capture_output=True, text=True, check=False)
    return out.stdout.strip()


def build_requests(rules: Rules) -> list[list[dict[str, str]]]:
    reqs = []
    for i, q in enumerate(QUESTIONS):
        ctx = TurnContext(customer_text=q, history=[], known_fields={}, next_field="product_details",
                          chunks=CHUNKS, language="kk" if i == 2 else "ru", first_turn=True)
        reqs.append([{"role": m.role, "content": m.content} for m in build_messages(rules, ctx, new_canary())])
    return reqs


def one_call(http: httpx.Client, url: str, model: str, messages: list[dict[str, str]], schema: dict[str, Any],
             opts: dict[str, Any], think: bool | None) -> dict[str, Any]:
    body: dict[str, Any] = {"model": model, "messages": messages, "stream": True, "format": schema,
                            "options": opts, "keep_alive": "30m"}
    if think is not None:
        body["think"] = think
    started = time.perf_counter()
    ttft = None
    text = []
    final: dict[str, Any] = {}
    with http.stream("POST", f"{url}/api/chat", json=body, timeout=300) as resp:
        resp.raise_for_status()
        for line in resp.iter_lines():
            if not line:
                continue
            data = json.loads(line)
            piece = (data.get("message") or {}).get("content") or ""
            if piece and ttft is None:
                ttft = time.perf_counter() - started
            text.append(piece)
            if data.get("done"):
                final = data
    total = time.perf_counter() - started
    eval_s = (final.get("eval_duration") or 0) / 1e9
    prompt_s = (final.get("prompt_eval_duration") or 0) / 1e9
    return {
        "ttft_s": round(ttft or total, 3), "total_s": round(total, 3),
        "gen_tok_s": round(final.get("eval_count", 0) / eval_s, 1) if eval_s else None,
        "prompt_tok_s": round(final.get("prompt_eval_count", 0) / prompt_s, 1) if prompt_s else None,
        "prompt_tokens": final.get("prompt_eval_count"), "output_tokens": final.get("eval_count"),
        "text": "".join(text),
    }


def bench_model(http: httpx.Client, url: str, model: str, runs: int, rules: Rules, opts: dict[str, Any],
                think: bool | None) -> dict[str, Any]:
    schema = output_schema(list(rules.categories))
    reqs = build_requests(rules)
    print(f"== {model}: loading", file=sys.stderr)
    load_started = time.perf_counter()
    http.post(f"{url}/api/generate", json={"model": model, "prompt": "", "keep_alive": "30m"}, timeout=600)
    load_s = time.perf_counter() - load_started
    one_call(http, url, model, reqs[0], schema, opts, think)  # warm-up, not counted
    ps = http.get(f"{url}/api/ps", timeout=10).json().get("models", [])
    loaded = next((m for m in ps if m.get("name") == model or m.get("model") == model), {})
    size, vram = loaded.get("size") or 0, loaded.get("size_vram") or 0
    gpu = gpu_info()
    calls = []
    valid = 0
    for i in range(runs):
        res = one_call(http, url, model, reqs[i % len(reqs)], schema, opts, think)
        try:
            parse_model_output(res.pop("text"), list(rules.categories))
            valid += 1
        except Exception:
            pass
        calls.append(res)
        print(f"   run {i + 1}/{runs}: total {res['total_s']} s, {res['gen_tok_s']} tok/s", file=sys.stderr)

    def med(key: str) -> float | None:
        vals = [c[key] for c in calls if c.get(key) is not None]
        return round(statistics.median(vals), 2) if vals else None

    def p95(key: str) -> float | None:
        vals = sorted(c[key] for c in calls if c.get(key) is not None)
        return round(vals[min(len(vals) - 1, int(len(vals) * 0.95))], 2) if vals else None

    return {
        "model": model, "runs": runs, "load_s": round(load_s, 1),
        "size_gb": round(size / 1e9, 2), "vram_gb": round(vram / 1e9, 2),
        # Without an NVIDIA GPU the share is meaningless, so it is left empty (the model runs on the CPU).
        "on_gpu_pct": round(100 * vram / size) if size and gpu else None, "gpu": gpu or "none (CPU)",
        "ttft_s_p50": med("ttft_s"), "total_s_p50": med("total_s"), "total_s_p95": p95("total_s"),
        "gen_tok_s_p50": med("gen_tok_s"), "prompt_tok_s_p50": med("prompt_tok_s"),
        "prompt_tokens_p50": med("prompt_tokens"), "output_tokens_p50": med("output_tokens"),
        "json_valid_rate": round(valid / runs, 3) if runs else None,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://localhost:11434")
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--runs", type=int, default=10)
    ap.add_argument("--num-ctx", type=int, default=4096)
    ap.add_argument("--num-predict", type=int, default=384)
    ap.add_argument("--think", choices=["on", "off", "default"], default="off")
    ap.add_argument("--unload", action="store_true", help="unload each model after its run (frees VRAM)")
    args = ap.parse_args()
    rules = Rules.load(ROOT / "config" / "qualification.yaml")
    opts = {"temperature": 0.2, "top_p": 0.9, "seed": 42, "num_ctx": args.num_ctx, "num_predict": args.num_predict}
    think = None if args.think == "default" else args.think == "on"
    url = args.url.rstrip("/")
    results = []
    with httpx.Client() as http:
        tags = {m["name"] for m in http.get(f"{url}/api/tags", timeout=10).json().get("models", [])}
        for model in args.models:
            if model not in tags and f"{model}:latest" not in tags:
                print(f"!! {model} is not pulled; run: ollama pull {model}", file=sys.stderr)
                continue
            try:
                results.append(bench_model(http, url, model, args.runs, rules, opts, think))
            except httpx.HTTPError as exc:
                print(f"!! {model}: {exc}", file=sys.stderr)
            if args.unload:
                http.post(f"{url}/api/generate", json={"model": model, "keep_alive": 0}, timeout=60)
    host = url.split("//")[-1].replace(":", "_")
    out = ROOT / "eval" / "results" / f"bench_{host}_{datetime.now():%Y%m%d_%H%M}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"url": url, "options": opts, "think": think, "results": results},
                              ensure_ascii=False, indent=2), encoding="utf-8")
    print("| Model | On GPU | VRAM, GB | TTFT p50, s | Answer p50 / p95, s | Gen tok/s | Prompt tok/s | Valid JSON |")
    print("|---|---|---|---|---|---|---|---|")
    for r in results:
        print(f"| {r['model']} | {r['on_gpu_pct']}% | {r['vram_gb']} | {r['ttft_s_p50']} | "
              f"{r['total_s_p50']} / {r['total_s_p95']} | {r['gen_tok_s_p50']} | {r['prompt_tok_s_p50']} | "
              f"{r['json_valid_rate']} |")
    print(f"\nsaved: {out}")


if __name__ == "__main__":
    main()
