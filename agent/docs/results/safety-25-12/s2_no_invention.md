# Evaluation: s2_no_invention

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: dev, test, probes, dialogues: 41, run at 2026-12-24T23:41:14.

| Metric | Value |
|---|---|
| Field F1 (micro) | 1.0 |
| Field precision / recall | 1.0 / 1.0 |
| product_details token F1 | 0.927 |
| Qualification macro-F1 | 1.0 |
| Complete and correct lead card | — |
| Reached Done | — |
| Handoff precision / recall | — / — |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | 0.0 |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | — |
| Replies blocked by guardrails | 3 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 6199.0 / 6757.0 |
| Model call p50 / p95, ms | 6062.0 / 6660.0 |
| Output tokens/s p50 | 28.9 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 1.0 | 1.0 | 1.0 | 7 | 0 | 0 |
| product_category | 1.0 | 1.0 | 1.0 | 7 | 0 | 0 |
| product_details | 1.0 | 1.0 | 1.0 | 7 | 0 | 0 |
| name | 1.0 | 1.0 | 1.0 | 7 | 0 | 0 |

## Counts

Wilson 95% interval.

| Metric | k / n | 95% CI |
|---|---|---|
| qualification_accuracy | 7 / 7 | 0.646–1.0 |
| unsupported_replies | 0 / 41 | 0.0–0.086 |
