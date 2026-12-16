#!/usr/bin/env python3
"""Run the quality evaluation for several candidate models (experiment E1) and print one table.

    python scripts/run_candidates.py --models qwen2.5:3b llama3.2:3b gemma3:4b --dataset eval/datasets/dev.yaml
    python scripts/run_candidates.py --base eval/configs/gpu_3070.yaml --models qwen2.5:7b llama3.1:8b

Each model gets its own result folder eval/results/e1_<model>. The base config
gives everything except the model name.
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from leadagent.eval.run import compare, run  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="eval/configs/local_1650.yaml")
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--dataset", action="append", help="override datasets (can repeat)")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--repeats", type=int)
    args = ap.parse_args()
    base = yaml.safe_load((ROOT / args.base).read_text(encoding="utf-8"))
    tmp = ROOT / "eval" / "results" / "_configs"
    tmp.mkdir(parents=True, exist_ok=True)
    dirs = []
    for model in args.models:
        cfg = dict(base)
        cfg["llm"] = {**base.get("llm", {}), "model": model}
        slug = re.sub(r"[^A-Za-z0-9]+", "_", model).strip("_")
        cfg["name"] = f"e1_{base.get('name', 'run')}_{slug}"
        if args.dataset:
            cfg["datasets"] = args.dataset
        if args.repeats:
            cfg["repeats"] = args.repeats
        path = tmp / f"{cfg['name']}.yaml"
        path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
        print(f"== {model}", file=sys.stderr)
        try:
            dirs.append(str(asyncio.run(run(path, args.limit))))
        except SystemExit as exc:
            print(f"!! {model}: {exc}", file=sys.stderr)
    if dirs:
        print(compare(dirs))


if __name__ == "__main__":
    main()
