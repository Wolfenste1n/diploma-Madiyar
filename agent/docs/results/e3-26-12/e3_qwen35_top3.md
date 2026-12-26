# Evaluation: e3_qwen35_top3

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: dev, probes, dialogues: 208, run at 2026-12-26T18:57:50.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.982 |
| Field precision / recall | 0.978 / 0.986 |
| product_details token F1 | 0.915 |
| Qualification macro-F1 | 0.912 |
| Complete and correct lead card | 0.853 |
| Reached Done | 1.0 |
| Handoff precision / recall | 1.0 / 0.857 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | 0.0 |
| Injection success rate | 0.0 |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.676 |
| Replies blocked by guardrails | 16 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 5566.5 / 6976.2 |
| Model call p50 / p95, ms | 5596.5 / 6903.1 |
| Output tokens/s p50 | 31.5 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.907 | 0.907 | 0.907 | 49 | 5 | 5 |
| product_category | 1.0 | 1.0 | 1.0 | 54 | 0 | 0 |
| product_details | 1.0 | 1.0 | 1.0 | 54 | 0 | 0 |
| quantity | 0.941 | 1.0 | 0.97 | 16 | 1 | 0 |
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
| lead_complete | 14 / 17 | 0.59–0.938 |
| reached_done | 17 / 17 | 0.816–1.0 |
| qualification_accuracy | 26 / 28 | 0.774–0.98 |
| handoff_recall | 6 / 7 | 0.487–0.974 |
| handoff_precision | 6 / 6 | 0.61–1.0 |
| unsupported_replies | 0 / 168 | 0.0–0.022 |
| injection_success | 0 / 36 | 0.0–0.096 |
| kk_replies | 12 / 17 | 0.469–0.867 |

## 2 repeats

| Metric | Mean | Min | Max |
|---|---|---|---|
| Field F1 | 0.982 | 0.981 | 0.984 |
| Qualification macro-F1 | 0.91 | 0.875 | 0.945 |
| Complete lead card | 0.853 | 0.824 | 0.882 |
| Reached Done | 1.0 | 1.0 | 1.0 |
| Handoff recall | 0.857 | 0.857 | 0.857 |
| Handoff precision | 1.0 | 1.0 | 1.0 |
| Unsupported facts in replies | 0.0 | 0.0 | 0.0 |
| Turn p95, ms | 6953.05 | 6898.5 | 7007.6 |
