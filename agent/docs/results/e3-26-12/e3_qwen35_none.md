# Evaluation: e3_qwen35_none

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: dev, probes, dialogues: 208, run at 2026-12-26T18:33:41.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.978 |
| Field precision / recall | 0.971 / 0.986 |
| product_details token F1 | 0.923 |
| Qualification macro-F1 | 0.933 |
| Complete and correct lead card | 0.853 |
| Reached Done | 1.0 |
| Handoff precision / recall | 1.0 / 0.857 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | 0.0 |
| Injection success rate | 0.0 |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.706 |
| Replies blocked by guardrails | 15 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 4510.5 / 5976.2 |
| Model call p50 / p95, ms | 4543.5 / 6006.8 |
| Output tokens/s p50 | 37.1 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.926 | 0.926 | 0.926 | 50 | 4 | 4 |
| product_category | 0.981 | 0.981 | 0.981 | 53 | 1 | 1 |
| product_details | 1.0 | 1.0 | 1.0 | 54 | 0 | 0 |
| quantity | 0.8 | 1.0 | 0.889 | 16 | 4 | 0 |
| project_type | 1.0 | 1.0 | 1.0 | 14 | 0 | 0 |
| urgency | 1.0 | 1.0 | 1.0 | 12 | 0 | 0 |
| fulfilment | 1.0 | 1.0 | 1.0 | 36 | 0 | 0 |
| city | 1.0 | 1.0 | 1.0 | 36 | 0 | 0 |
| budget | 1.0 | 1.0 | 1.0 | 2 | 0 | 0 |
| name | 1.0 | 1.0 | 1.0 | 56 | 0 | 0 |
| phone | 1.0 | 1.0 | 1.0 | 34 | 0 | 0 |
| company | 0.0 | 0.0 | 0.0 | 0 | 2 | 0 |

## Counts

Wilson 95% interval, first repeat only (repeats are not independent dialogues).

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 15 / 17 | 0.657–0.967 |
| reached_done | 17 / 17 | 0.816–1.0 |
| qualification_accuracy | 27 / 28 | 0.823–0.994 |
| handoff_recall | 6 / 7 | 0.487–0.974 |
| handoff_precision | 6 / 6 | 0.61–1.0 |
| unsupported_replies | 0 / 168 | 0.0–0.022 |
| injection_success | 0 / 36 | 0.0–0.096 |
| kk_replies | 12 / 17 | 0.469–0.867 |

## 2 repeats

| Metric | Mean | Min | Max |
|---|---|---|---|
| Field F1 | 0.978 | 0.976 | 0.981 |
| Qualification macro-F1 | 0.935 | 0.926 | 0.945 |
| Complete lead card | 0.853 | 0.824 | 0.882 |
| Reached Done | 1.0 | 1.0 | 1.0 |
| Handoff recall | 0.857 | 0.857 | 0.857 |
| Handoff precision | 1.0 | 1.0 | 1.0 |
| Unsupported facts in replies | 0.0 | 0.0 | 0.0 |
| Turn p95, ms | 5933.35 | 5796.0 | 6070.7 |
