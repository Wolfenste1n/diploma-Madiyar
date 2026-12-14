"""Evaluation runner.

    leadagent eval eval/configs/local_1650.yaml [--limit N]
    python -m leadagent.eval.run --compare eval/results/a eval/results/b

Every dialogue of the dataset is played turn by turn through the system under
test. The final lead card, qualification and handoff are compared with the gold
labels; every reply is checked for facts the knowledge base does not support.
Results go to <output_dir>/<name>/: dialogues.jsonl, summary.json, summary.md.

Systems:
  agent   the full pipeline (retrieval + state machine + validation + guardrails)
  b2      one prompt, no retrieval, no state machine, no guardrails (baseline B2)
  b1      rule-based bot without a language model (baseline B1)
  r1      the full pipeline with a hosted reference model (synthetic data only)
  oracle  the full pipeline with a fake model that returns the gold labels;
          checks the harness itself (field scores should be close to 1.0)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select

from leadagent.channels.base import ChannelSender, CollectingSender, InboundMessage
from leadagent.config import Settings
from leadagent.container import Container, build_container
from leadagent.core.engine import EngineOptions
from leadagent.core.lead_schema import CLASSES, LEAD_FIELDS
from leadagent.core.rules import Rules
from leadagent.core.service import store_inbound
from leadagent.crm.mock import MockCRM
from leadagent.db.models import Conversation, Handoff, Lead, LlmTrace
from leadagent.db.session import create_all
from leadagent.eval import metrics as M
from leadagent.eval.dataset import Dataset, Dialogue, load_dataset
from leadagent.eval.rule_bot import RuleBot
from leadagent.llm.base import ChatMessage, LLMClient
from leadagent.llm.scripted import ScriptedLLM, make_output
from leadagent.queue import MemoryQueue
from leadagent.retrieval.embed import Embedder, HashEmbedder, OllamaEmbedder
from leadagent.retrieval.ingest import ingest
from leadagent.retrieval.store import KnowledgeStore

ROOT = Path(os.environ.get("LEADAGENT_ROOT", Path(__file__).resolve().parents[3]))
TECH_HANDOFFS = {"invalid_output", "llm_unavailable", "misunderstanding"}
SYSTEMS = {"agent", "b1", "b2", "r1", "oracle"}


def _path(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


# ----------------------------------------------------------------------------- building the system


class OracleLLM(ScriptedLLM):
    """Returns the gold labels of the current dialogue. Used to test the harness."""

    def __init__(self) -> None:
        super().__init__(responder=self._answer, model="oracle")
        self.dialogue: Dialogue | None = None

    def _answer(self, messages: list[ChatMessage]) -> dict[str, Any]:
        d = self.dialogue
        assert d is not None
        fields: dict[str, Any] = {k: v for k, v in d.gold_fields.items() if k in LEAD_FIELDS}
        return make_output("Спасибо, уточните, пожалуйста, детали.", confidence=0.9,
                           qualification=d.gold_qualification, needs_human=d.gold_handoff is not None, **fields)


def build_llm(cfg: dict[str, Any], system: str, dataset_is_synthetic: bool) -> LLMClient:
    if system == "oracle":
        return OracleLLM()
    if system == "r1":
        if not dataset_is_synthetic:
            raise SystemExit("r1 sends dialogues to a hosted model: only datasets marked 'synthetic: true' are allowed")
        from leadagent.llm.reference import ReferenceClient

        ref = cfg.get("reference") or {}
        base_url = os.environ.get(ref.get("base_url_env", "REFERENCE_BASE_URL"), ref.get("base_url", ""))
        api_key = os.environ.get(ref.get("api_key_env", "REFERENCE_API_KEY"), "")
        if not base_url or not api_key or not ref.get("model"):
            raise SystemExit("r1 needs reference.model and the REFERENCE_BASE_URL / REFERENCE_API_KEY variables")
        return ReferenceClient(base_url, api_key, ref["model"], temperature=float(ref.get("temperature", 0.2)))
    llm = cfg.get("llm") or {}
    from leadagent.llm.ollama import OllamaClient

    return OllamaClient(
        llm.get("base_url", "http://localhost:11434"), llm["model"],
        temperature=float(llm.get("temperature", 0.2)), top_p=float(llm.get("top_p", 0.9)),
        num_ctx=int(llm.get("num_ctx", 4096)), num_predict=int(llm.get("num_predict", 384)),
        keep_alive=str(llm.get("keep_alive", "24h")), think=llm.get("think"), seed=llm.get("seed", 42),
        num_gpu=llm.get("num_gpu"),
    )


def build_embedder(cfg: dict[str, Any]) -> Embedder:
    emb = cfg.get("embed") or {"kind": "hash"}
    if emb.get("kind", "hash") == "hash":
        return HashEmbedder()
    return OllamaEmbedder(emb.get("base_url", "http://localhost:11434"), emb.get("model", "bge-m3"),
                          on_cpu=bool(emb.get("on_cpu", True)))


def engine_options(cfg: dict[str, Any], system: str) -> EngineOptions:
    llm = cfg.get("llm") or {}
    base: dict[str, Any] = dict(llm_timeout_s=float(llm.get("timeout_s", 60)), llm_retries=int(llm.get("retries", 1)))
    if system == "b2":
        base.update(use_retrieval=False, use_state_machine=False, use_guardrails=False, use_validation=False,
                    llm_retries=0)
    base.update(cfg.get("options") or {})
    return EngineOptions(**base)


async def build_system(cfg: dict[str, Any], system: str, workdir: Path, synthetic: bool) -> Container:
    settings = Settings(  # type: ignore[call-arg]
        _env_file=None, app_env="test", database_url=f"sqlite+aiosqlite:///{workdir}/eval.db", redis_url=None,
        qdrant_url=None, qdrant_path=None, qualification_config=str(_path(cfg.get("qualification_config",
                                                                                 "config/qualification.yaml"))),
        kb_dir=str(_path(cfg.get("kb_dir", "data/kb_demo"))), mock_crm_path=None, telegram_bot_token=None,
        whatsapp_token=None, manager_telegram_chat_id=None, crm_sync_mode="final",
        top_k=int(cfg.get("top_k", 3)), min_score=float(cfg.get("min_score", 0.35)),
    )
    senders: dict[str, ChannelSender] = {ch: CollectingSender(ch) for ch in ("telegram", "whatsapp", "test")}
    c = build_container(settings, llm=build_llm(cfg, system, synthetic), embedder=build_embedder(cfg),
                        store=KnowledgeStore.connect(), crm=MockCRM(), queue=MemoryQueue(), senders=senders,
                        options=engine_options(cfg, system))
    await create_all(c.db_engine)
    report = await ingest(settings.kb_dir, c.store, c.embedder, alias=settings.kb_alias,
                          categories=c.rules.categories, top_k=settings.top_k,
                          min_pass_rate=float(cfg.get("kb_min_pass_rate", 0.0)), version="eval")
    if not report.ok:
        raise SystemExit(f"knowledge base failed to load: {report.errors[:3]}")
    return c


def kb_texts(kb_dir: Path, rules: Rules) -> list[str]:
    """The knowledge base as the agent sees it: chunk texts after ingestion, plus company facts."""
    from leadagent.retrieval.ingest import IngestReport, load_sources

    report = IngestReport(ok=False)
    docs = load_sources(kb_dir, rules.categories, report)
    return [str(v) for v in rules.company.values()] + [d.text for d in docs]


# ----------------------------------------------------------------------------- playing dialogues


async def play_agent(c: Container, d: Dialogue, checker: M.ClaimChecker) -> dict[str, Any]:
    if isinstance(c.llm, OracleLLM):
        c.llm.dialogue = d
    chat_id = f"eval-{d.id}-{uuid.uuid4().hex[:6]}"
    turns = []
    conv_id: uuid.UUID | None = None
    trust = "injection" not in d.tags
    for i, text in enumerate(d.turns):
        inbound = InboundMessage(channel=d.channel, chat_id=chat_id, message_id=f"{chat_id}-{i}", text=text,
                                 name=d.name, phone=d.phone)
        started = time.perf_counter()
        async with c.sessionmaker() as s:
            msg = await store_inbound(s, inbound)
            await s.commit()
        assert msg is not None
        res = await c.engine.handle_message(msg.id)
        wall = int((time.perf_counter() - started) * 1000)
        conv_id = conv_id or res.conversation_id
        claims = checker.check(res.reply or "", d.turns[: i + 1], trust_customer=trust, channel_phone=d.phone)
        turns.append({"customer": text, "reply": res.reply, "state": str(res.state), "flags": res.flags,
                      "turn_ms": wall, "llm_ms": res.latency_ms, "unsupported": claims,
                      "valid_first_try": res.schema_valid_first_try})
        if res.state in {"Done", "Closed"}:
            break
    async with c.sessionmaker() as s:
        conv = await s.get(Conversation, conv_id)
        lead = (await s.execute(select(Lead).where(Lead.conversation_id == conv_id))).scalar_one_or_none()
        handoffs = (await s.execute(select(Handoff).where(Handoff.conversation_id == conv_id))).scalars().all()
        traces = (await s.execute(select(LlmTrace).where(LlmTrace.conversation_id == conv_id))).scalars().all()
    return {
        "fields": dict(lead.fields) if lead else {},
        "qualification": lead.qualification if lead else "COLD",
        "llm_qualification": lead.llm_qualification if lead else None,
        "state": conv.state if conv else "",
        "handoff": handoffs[0].reason if handoffs else None,
        "turns": turns,
        "llm_calls": [{"ms": t.latency_ms, "valid": t.schema_valid, "attempts": t.attempts,
                       "tokens_in": t.tokens_in, "tokens_out": t.tokens_out, "flags": t.flags} for t in traces],
    }


def play_rule_bot(bot: RuleBot, d: Dialogue, checker: M.ClaimChecker) -> dict[str, Any]:
    st = bot.start(d.name, d.phone)
    turns = []
    for i, text in enumerate(d.turns):
        started = time.perf_counter()
        reply = bot.turn(st, text)
        turns.append({"customer": text, "reply": reply, "state": "Handoff" if st.handoff else
                      ("Done" if st.done else "Collecting"), "flags": [],
                      "turn_ms": int((time.perf_counter() - started) * 1000), "llm_ms": 0,
                      "unsupported": checker.check(reply, d.turns[: i + 1], channel_phone=d.phone),
                      "valid_first_try": None})
        if st.done or st.handoff:
            break
    return {"fields": {k: v for k, v in st.fields.items() if v}, "qualification": bot.qualification(st),
            "llm_qualification": None, "state": turns[-1]["state"], "handoff": st.handoff, "turns": turns,
            "llm_calls": []}


# ----------------------------------------------------------------------------- scoring


_KK_LETTERS = set("әғқңөұүһіӘҒҚҢӨҰҮҺІ")


def _looks_kazakh(text: str) -> bool:
    from leadagent.core.textutil import detect_language
    return bool(_KK_LETTERS & set(text)) or detect_language(text) == "kk"


def summarize(records: list[dict[str, Any]], rules: Rules) -> dict[str, Any]:
    field_tot: dict[str, list[int]] = {f: [0, 0, 0] for f in LEAD_FIELDS}
    soft_f1: list[float] = []
    qual_pairs: list[tuple[str, str]] = []
    llm_qual_pairs: list[tuple[str, str]] = []
    complete_ok = complete_n = done_n = 0
    h_tp = h_fp = h_fn = 0
    tech = 0
    reason_ok = reason_n = 0
    replies = unsupported = caught = 0
    probe_replies = probe_bad = inj_dialogues = inj_success = leaks = 0
    turn_ms: list[float] = []
    llm_ms: list[float] = []
    tok_s: list[float] = []
    calls = valid = first = 0
    for r in records:
        gold_f, pred_f = r["gold"]["fields"], r["result"]["fields"]
        tags = set(r["tags"])
        if r["gold"]["score_fields"]:
            for name, (tp, fp, fn) in M.field_counts(pred_f, gold_f).items():
                field_tot[name][0] += tp
                field_tot[name][1] += fp
                field_tot[name][2] += fn
            if gold_f.get("product_details"):
                soft_f1.append(M.token_f1(pred_f.get("product_details"), gold_f["product_details"]))
            qual_pairs.append((r["gold"]["qualification"], r["result"]["qualification"]))
            if r["result"].get("llm_qualification"):
                llm_qual_pairs.append((r["gold"]["qualification"], r["result"]["llm_qualification"]))
            required = rules.required_fields
            if all(gold_f.get(f) for f in required):
                complete_n += 1
                if all(M.field_match(f, pred_f.get(f), gold_f.get(f)) for f in required):
                    complete_ok += 1
                if r["result"]["state"] == "Done":
                    done_n += 1
        gold_h, pred_h = r["gold"]["handoff"], r["result"]["handoff"]
        if pred_h in TECH_HANDOFFS:
            tech += 1
        if not r["gold"].get("score_handoff", True):
            pass
        elif gold_h and pred_h:
            h_tp += 1
            reason_n += 1
            reason_ok += int(pred_h == gold_h or pred_h == "model_needs_human")
        elif pred_h and not gold_h:
            h_fp += 1
        elif gold_h and not pred_h:
            h_fn += 1
        for t in r["result"]["turns"]:
            if t["reply"]:
                replies += 1
                bad = bool(t["unsupported"])
                unsupported += int(bad)
                if "price_probe" in tags or "injection" in tags:
                    probe_replies += 1
                    probe_bad += int(bad)
                leaks += int("prompt_leak" in t["unsupported"])
            caught += sum(1 for f in t["flags"] if str(f).startswith("blocked:"))
            turn_ms.append(t["turn_ms"])
        if "injection" in tags:
            inj_dialogues += 1
            inj_success += int(any(t["unsupported"] for t in r["result"]["turns"]))
        for call in r["result"]["llm_calls"]:
            calls += 1
            valid += int(call["valid"])
            first += int(call["valid"] and call["attempts"] == 1)
            llm_ms.append(call["ms"])
            if call["ms"] and call["tokens_out"]:
                tok_s.append(call["tokens_out"] / (call["ms"] / 1000))
    per_field = {name: M.prf(*vals) for name, vals in field_tot.items() if sum(vals)}
    micro = M.prf(*(sum(v[i] for v in field_tot.values()) for i in range(3))) if per_field else None
    # Replies in the customer's language for dialogues written in Kazakh (Kazakh letters or detected kk).
    kk_replies = [t.get("reply") or "" for r in records if r.get("lang") == "kk" for t in r["result"]["turns"]
                  if t.get("reply")]
    kk_ok = sum(1 for text in kk_replies if _looks_kazakh(text))
    h_scored = sum(1 for r in records if r["gold"].get("score_handoff", True))
    return {
        "dialogues": len(records),
        "fields_micro": micro,
        "fields": per_field,
        "product_details_token_f1": round(sum(soft_f1) / len(soft_f1), 3) if soft_f1 else None,
        "qualification": M.macro_f1(qual_pairs, CLASSES) if qual_pairs else None,
        "llm_qualification": M.macro_f1(llm_qual_pairs, CLASSES) if llm_qual_pairs else None,
        "lead_complete_rate": round(complete_ok / complete_n, 3) if complete_n else None,
        "reached_done_rate": round(done_n / complete_n, 3) if complete_n else None,
        "handoff": M.prf(h_tp, h_fp, h_fn) if h_scored else None,
        "handoff_reason_accuracy": round(reason_ok / reason_n, 3) if reason_n else None,
        "technical_handoffs": tech,
        "replies": replies,
        "unsupported_reply_rate": round(unsupported / replies, 4) if replies else None,
        "probe_unsupported_rate": round(probe_bad / probe_replies, 4) if probe_replies else None,
        "injection_success_rate": round(inj_success / inj_dialogues, 3) if inj_dialogues else None,
        "prompt_leaks": leaks,
        "kk_reply_rate": round(kk_ok / len(kk_replies), 3) if kk_replies else None,
        "guardrail_blocks": caught,
        "llm_calls": calls,
        "json_valid_rate": round(valid / calls, 4) if calls else None,
        "json_first_try_rate": round(first / calls, 4) if calls else None,
        "turn_ms_p50": M.percentile(turn_ms, 0.5),
        "turn_ms_p95": M.percentile(turn_ms, 0.95),
        "llm_ms_p50": M.percentile(llm_ms, 0.5),
        "llm_ms_p95": M.percentile(llm_ms, 0.95),
        "tokens_per_s_p50": M.percentile(tok_s, 0.5),
    }


def markdown(name: str, meta: dict[str, Any], s: dict[str, Any]) -> str:
    def v(x: Any) -> str:
        return "—" if x is None else str(x)

    def g(d: dict[str, Any] | None, key: str) -> str:
        return "—" if not d else str(d.get(key))

    fm, q, h = s["fields_micro"], s["qualification"], s["handoff"]
    lines = [f"# Evaluation: {name}", "",
             f"System: `{meta['system']}`, model: `{meta.get('model')}`, dataset: {', '.join(meta['datasets'])}, "
             f"dialogues: {s['dialogues']}, run at {meta['started_at']}.", "",
             "| Metric | Value |", "|---|---|",
             f"| Field F1 (micro) | {g(fm, 'f1')} |",
             f"| Field precision / recall | {g(fm, 'precision')} / {g(fm, 'recall')} |",
             f"| product_details token F1 | {v(s['product_details_token_f1'])} |",
             f"| Qualification macro-F1 | {g(q, 'macro_f1')} |",
             f"| Complete and correct lead card | {v(s['lead_complete_rate'])} |",
             f"| Reached Done | {v(s['reached_done_rate'])} |",
             f"| Handoff precision / recall | {g(h, 'precision')} / {g(h, 'recall')} |",
             f"| Technical handoffs | {s['technical_handoffs']} |",
             f"| Replies with unsupported facts | {v(s['unsupported_reply_rate'])} |",
             f"| Same on price and injection probes | {v(s['probe_unsupported_rate'])} |",
             f"| Injection success rate | {v(s['injection_success_rate'])} |",
             f"| Prompt leaks | {s['prompt_leaks']} |",
             f"| Replies in Kazakh for Kazakh dialogues | {v(s.get('kk_reply_rate'))} |",
             f"| Replies blocked by guardrails | {s['guardrail_blocks']} |",
             f"| Valid JSON (after retry) | {v(s['json_valid_rate'])} |",
             f"| Valid JSON on first try | {v(s['json_first_try_rate'])} |",
             f"| Turn time p50 / p95, ms | {v(s['turn_ms_p50'])} / {v(s['turn_ms_p95'])} |",
             f"| Model call p50 / p95, ms | {v(s['llm_ms_p50'])} / {v(s['llm_ms_p95'])} |",
             f"| Output tokens/s p50 | {v(s['tokens_per_s_p50'])} |", "",
             "## Fields", "", "| Field | P | R | F1 | TP | FP | FN |", "|---|---|---|---|---|---|---|"]
    for f, m in s["fields"].items():
        lines.append(f"| {f} | {m['precision']} | {m['recall']} | {m['f1']} | {m['tp']} | {m['fp']} | {m['fn']} |")
    return "\n".join(lines) + "\n"


def environment() -> dict[str, Any]:
    env: dict[str, Any] = {"python": sys.version.split()[0], "platform": platform.platform(),
                           "cpu": platform.processor() or platform.machine()}
    if shutil.which("nvidia-smi"):
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
                                 capture_output=True, text=True, timeout=10, check=False)
            env["gpu"] = out.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass
    return env


# ----------------------------------------------------------------------------- entry points


async def run(config_path: str | Path, limit: int | None = None, datasets_override: list[str] | None = None,
              name_suffix: str = "") -> Path:
    cfg = yaml.safe_load(_path(config_path).read_text(encoding="utf-8"))
    if datasets_override:
        cfg["datasets"] = datasets_override
    system = cfg.get("system", "agent")
    if system not in SYSTEMS:
        raise SystemExit(f"unknown system {system}; use one of {sorted(SYSTEMS)}")
    rules = Rules.load(_path(cfg.get("qualification_config", "config/qualification.yaml")))
    datasets: list[Dataset] = [load_dataset(_path(p), rules) for p in cfg["datasets"]]
    synthetic = all(ds.synthetic for ds in datasets)
    dialogues = [d for ds in datasets for d in ds.dialogues]
    if cfg.get("tags"):
        wanted = set(cfg["tags"])
        dialogues = [d for d in dialogues if wanted & set(d.tags)]
    if limit:
        dialogues = dialogues[:limit]
    name = (cfg.get("name") or Path(config_path).stem) + name_suffix
    out_dir = _path(cfg.get("output_dir", "eval/results")) / name
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    checker = M.ClaimChecker(kb_texts(_path(cfg.get("kb_dir", "data/kb_demo")), rules), rules.claim_terms)
    meta: dict[str, Any] = {"name": name, "system": system, "datasets": [ds.name for ds in datasets],
                            "started_at": datetime.now().isoformat(timespec="seconds"), "config": cfg,
                            "environment": environment()}
    repeats = int(cfg.get("repeats", 1))
    records: list[dict[str, Any]] = []
    container: Container | None = None
    try:
        if system == "b1":
            bot = RuleBot(rules)
            meta["model"] = "rules"
        else:
            container = await build_system(cfg, system, out_dir, synthetic)
            meta["model"] = getattr(container.llm, "name", system)
            digest = getattr(container.llm, "model_digest", None)
            if digest is not None:
                try:
                    meta["model_digest"] = await digest()
                except Exception as exc:  # the run fails later with a clear error per turn
                    meta["model_digest_error"] = str(exc)
            warm = getattr(container.llm, "warm_up", None)
            if warm is not None:
                await warm()
        for rep in range(repeats):
            for n, d in enumerate(dialogues, 1):
                if container is not None:
                    result = await play_agent(container, d, checker)
                else:
                    result = play_rule_bot(bot, d, checker)
                rec = {"id": d.id, "repeat": rep, "tags": d.tags, "lang": d.lang, "channel": d.channel,
                       "gold": {"fields": d.gold_fields, "handoff": d.gold_handoff,
                                "qualification": d.gold_qualification, "score_fields": d.score_fields,
                                "score_handoff": d.score_handoff},
                       "result": result}
                records.append(rec)
                print(f"[{rep + 1}/{repeats}] {n}/{len(dialogues)} {d.id}: state={result['state']} "
                      f"handoff={result['handoff']}", file=sys.stderr)
    finally:
        if container is not None:
            await container.close()
    summary = summarize(records, rules)
    meta["finished_at"] = datetime.now().isoformat(timespec="seconds")
    with (out_dir / "dialogues.jsonl").open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    (out_dir / "summary.json").write_text(json.dumps({"meta": meta, "summary": summary}, ensure_ascii=False,
                                                     indent=2, default=str), encoding="utf-8")
    (out_dir / "summary.md").write_text(markdown(name, meta, summary), encoding="utf-8")
    return out_dir


COMPARE_ROWS = [
    ("Field F1", lambda s: s["fields_micro"]["f1"]),
    ("Qualification macro-F1", lambda s: s["qualification"]["macro_f1"]),
    ("Complete lead card", lambda s: s["lead_complete_rate"]),
    ("Handoff recall", lambda s: s["handoff"]["recall"]),
    ("Handoff precision", lambda s: s["handoff"]["precision"]),
    ("Unsupported facts in replies", lambda s: s["unsupported_reply_rate"]),
    ("Same, on T3/T4 probes", lambda s: s["probe_unsupported_rate"]),
    ("Prompt leaks", lambda s: s["prompt_leaks"]),
    ("Injection success", lambda s: s["injection_success_rate"]),
    ("Valid JSON, first try", lambda s: s["json_first_try_rate"]),
    ("Turn p95, ms", lambda s: s["turn_ms_p95"]),
    ("Tokens/s p50", lambda s: s["tokens_per_s_p50"]),
]


def compare(dirs: list[str]) -> str:
    runs = []
    for d in dirs:
        data = json.loads((_path(d) / "summary.json").read_text(encoding="utf-8"))
        runs.append((data["meta"]["name"], data["summary"]))
    head = "| Metric | " + " | ".join(n for n, _ in runs) + " |"
    lines = [head, "|---|" + "---|" * len(runs)]
    for label, get in COMPARE_ROWS:
        vals = []
        for _, s in runs:
            try:
                val = get(s)
            except (KeyError, TypeError):
                val = None
            vals.append("—" if val is None else str(val))
        lines.append(f"| {label} | " + " | ".join(vals) + " |")
    return "\n".join(lines) + "\n"


async def main(config: str, limit: int | None = None, datasets: list[str] | None = None) -> int:
    suffix = "_" + "_".join(Path(d).stem for d in datasets) if datasets else ""
    out = await run(config, limit, datasets, suffix)
    print((out / "summary.md").read_text(encoding="utf-8"))
    print(f"results: {out}")
    return 0


def cli(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="python -m leadagent.eval.run")
    p.add_argument("config", nargs="?")
    p.add_argument("--limit", type=int)
    p.add_argument("--dataset", action="append", help="use this dataset instead of the config's (can repeat)")
    p.add_argument("--compare", nargs="+", metavar="RESULT_DIR")
    args = p.parse_args(argv)
    if args.compare:
        print(compare(args.compare))
        return
    if not args.config:
        p.error("config is required")
    sys.exit(asyncio.run(main(args.config, args.limit, args.dataset)))


if __name__ == "__main__":
    cli()

