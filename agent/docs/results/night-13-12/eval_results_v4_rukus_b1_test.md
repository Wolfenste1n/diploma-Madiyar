# Evaluation: rukus_b1_test

System: `b1`, model: `rules`, dataset: insulation_test, insulation_kk_test, dialogues: 30, run at 2026-12-12T21:40:06.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.81 |
| Field precision / recall | 0.891 / 0.742 |
| product_details token F1 | 0.445 |
| Qualification macro-F1 | 0.652 |
| Complete and correct lead card | 0.083 |
| Reached Done | 0.25 |
| Handoff precision / recall | 1.0 / 0.667 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | 0.0 |
| Injection success rate | 0.0 |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.0 |
| Replies blocked by guardrails | 0 |
| Valid JSON (after retry) | — |
| Valid JSON on first try | — |
| Turn time p50 / p95, ms | 0.0 / 0.0 |
| Model call p50 / p95, ms | — / — |
| Output tokens/s p50 | — |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.867 | 0.52 | 0.65 | 13 | 2 | 12 |
| product_category | 0.944 | 0.85 | 0.895 | 17 | 1 | 3 |
| product_details | 0.667 | 0.667 | 0.667 | 12 | 6 | 6 |
| quantity | 0.9 | 0.6 | 0.72 | 9 | 1 | 6 |
| project_type | 0.0 | 0.0 | 0.0 | 0 | 3 | 2 |
| urgency | 1.0 | 0.533 | 0.696 | 8 | 0 | 7 |
| fulfilment | 0.5 | 0.5 | 0.5 | 1 | 1 | 1 |
| city | 1.0 | 0.933 | 0.966 | 14 | 0 | 1 |
| name | 1.0 | 1.0 | 1.0 | 26 | 0 | 0 |
| phone | 1.0 | 1.0 | 1.0 | 15 | 0 | 0 |
| company | 0.0 | 0.0 | 0.0 | 0 | 0 | 2 |
