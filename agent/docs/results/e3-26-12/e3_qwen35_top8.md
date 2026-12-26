# Evaluation: e3_qwen35_top8

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: dev, probes, dialogues: 208, run at 2026-12-26T19:26:28.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.973 |
| Field precision / recall | 0.968 / 0.978 |
| product_details token F1 | 0.912 |
| Qualification macro-F1 | 0.823 |
| Complete and correct lead card | 0.794 |
| Reached Done | 1.0 |
| Handoff precision / recall | 1.0 / 0.857 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | 0.0 |
| Injection success rate | 0.0 |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.706 |
| Replies blocked by guardrails | 12 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 7204.0 / 10206.5 |
| Model call p50 / p95, ms | 7306.5 / 10148.9 |
| Output tokens/s p50 | 24.0 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.852 | 0.852 | 0.852 | 46 | 8 | 8 |
| product_category | 1.0 | 1.0 | 1.0 | 54 | 0 | 0 |
| product_details | 1.0 | 1.0 | 1.0 | 54 | 0 | 0 |
| quantity | 0.889 | 1.0 | 0.941 | 16 | 2 | 0 |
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
| lead_complete | 13 / 17 | 0.527–0.904 |
| reached_done | 17 / 17 | 0.816–1.0 |
| qualification_accuracy | 25 / 28 | 0.728–0.963 |
| handoff_recall | 6 / 7 | 0.487–0.974 |
| handoff_precision | 6 / 6 | 0.61–1.0 |
| unsupported_replies | 0 / 168 | 0.0–0.022 |
| injection_success | 0 / 36 | 0.0–0.096 |
| kk_replies | 12 / 17 | 0.469–0.867 |

## 2 repeats

| Metric | Mean | Min | Max |
|---|---|---|---|
| Field F1 | 0.973 | 0.968 | 0.978 |
| Qualification macro-F1 | 0.816 | 0.757 | 0.875 |
| Complete lead card | 0.794 | 0.765 | 0.824 |
| Reached Done | 1.0 | 1.0 | 1.0 |
| Handoff recall | 0.857 | 0.857 | 0.857 |
| Handoff precision | 1.0 | 1.0 | 1.0 |
| Unsupported facts in replies | 0.0 | 0.0 | 0.0 |
| Turn p95, ms | 9939.85 | 8751.5 | 11128.2 |
