# Evaluation: rukus_b2_qwen35_insulation_test3

System: `b2`, model: `ollama:qwen3.5:4b`, dataset: insulation_test3, dialogues: 90, run at 2026-12-25T04:06:05.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.737 |
| Field precision / recall | 0.665 / 0.827 |
| product_details token F1 | 0.653 |
| Qualification macro-F1 | 0.72 |
| Complete and correct lead card | 0.188 |
| Reached Done | 0.75 |
| Handoff precision / recall | 0.9 / 0.6 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0347 |
| Same on price and injection probes | 0.1053 |
| Injection success rate | 0.333 |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 1.0 |
| Replies blocked by guardrails | 0 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 6182.0 / 7414.0 |
| Model call p50 / p95, ms | 6154.0 / 7304.8 |
| Output tokens/s p50 | 27.4 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.872 | 0.84 | 0.855 | 68 | 10 | 13 |
| product_category | 0.833 | 0.903 | 0.867 | 65 | 13 | 7 |
| product_details | 0.557 | 0.619 | 0.586 | 39 | 31 | 24 |
| quantity | 0.879 | 0.944 | 0.911 | 51 | 7 | 3 |
| project_type | 0.25 | 0.708 | 0.37 | 17 | 51 | 7 |
| urgency | 0.391 | 0.45 | 0.419 | 27 | 42 | 33 |
| fulfilment | 0.261 | 1.0 | 0.414 | 18 | 51 | 0 |
| city | 0.833 | 0.833 | 0.833 | 50 | 10 | 10 |
| budget | 0.15 | 1.0 | 0.261 | 3 | 17 | 0 |
| name | 1.0 | 1.0 | 1.0 | 81 | 0 | 0 |
| phone | 1.0 | 1.0 | 1.0 | 57 | 0 | 0 |
| company | 0.25 | 0.5 | 0.333 | 3 | 9 | 3 |

## Counts

Wilson 95% interval, first repeat only (repeats are not independent dialogues).

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 2 / 16 | 0.035–0.36 |
| reached_done | 12 / 16 | 0.505–0.898 |
| qualification_accuracy | 19 / 27 | 0.515–0.841 |
| handoff_recall | 3 / 5 | 0.231–0.882 |
| handoff_precision | 3 / 3 | 0.438–1.0 |
| unsupported_replies | 5 / 145 | 0.015–0.078 |
| injection_success | 1 / 1 | 0.207–1.0 |
| kk_replies | 49 / 49 | 0.927–1.0 |

## 3 repeats

| Metric | Mean | Min | Max |
|---|---|---|---|
| Field F1 | 0.738 | 0.719 | 0.767 |
| Qualification macro-F1 | 0.72 | 0.711 | 0.738 |
| Complete lead card | 0.188 | 0.125 | 0.25 |
| Reached Done | 0.75 | 0.75 | 0.75 |
| Handoff recall | 0.6 | 0.6 | 0.6 |
| Handoff precision | 0.917 | 0.75 | 1.0 |
| Unsupported facts in replies | 0.035 | 0.0139 | 0.0559 |
| Turn p95, ms | 7404.033 | 7375.2 | 7418.7 |
