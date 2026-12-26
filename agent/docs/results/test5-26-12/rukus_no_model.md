# Evaluation: rukus_no_model_insulation_test5

System: `no_model`, model: `none`, dataset: insulation_test5, dialogues: 65, run at 2026-12-25T20:27:20.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.704 |
| Field precision / recall | 0.869 / 0.592 |
| product_details token F1 | 0.052 |
| Qualification macro-F1 | 0.605 |
| Complete and correct lead card | 0.02 |
| Reached Done | 0.184 |
| Handoff precision / recall | 0.125 / 0.167 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.95 |
| Replies blocked by guardrails | 295 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 84.0 / 179.3 |
| Model call p50 / p95, ms | 1.0 / 1.0 |
| Output tokens/s p50 | 10000.0 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.971 | 0.567 | 0.716 | 34 | 1 | 26 |
| product_category | 0.821 | 0.615 | 0.703 | 32 | 7 | 20 |
| product_details | 0.5 | 0.039 | 0.073 | 2 | 2 | 49 |
| quantity | 0.907 | 0.765 | 0.83 | 39 | 4 | 12 |
| project_type | 0.167 | 0.4 | 0.235 | 2 | 10 | 3 |
| urgency | 0.9 | 0.9 | 0.9 | 45 | 5 | 5 |
| fulfilment | 0.9 | 0.75 | 0.818 | 9 | 1 | 3 |
| city | 0.978 | 0.88 | 0.926 | 44 | 1 | 6 |
| name | 0.0 | 0.0 | 0.0 | 0 | 8 | 50 |
| phone | 1.0 | 1.0 | 1.0 | 51 | 0 | 0 |
| company | 0.0 | 0.0 | 0.0 | 0 | 0 | 4 |

## Counts

Wilson 95% interval.

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 1 / 49 | 0.004–0.107 |
| reached_done | 9 / 49 | 0.1–0.314 |
| qualification_accuracy | 37 / 60 | 0.49–0.729 |
| handoff_recall | 1 / 6 | 0.03–0.564 |
| handoff_precision | 1 / 8 | 0.022–0.471 |
| unsupported_replies | 0 / 313 | 0.0–0.012 |
| kk_replies | 151 / 159 | 0.904–0.974 |
