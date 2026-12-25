# Evaluation: rukus_b1_insulation_test4

System: `b1`, model: `rules`, dataset: insulation_test4, dialogues: 45, run at 2026-12-25T00:01:45.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.715 |
| Field precision / recall | 0.865 / 0.61 |
| product_details token F1 | 0.529 |
| Qualification macro-F1 | 0.705 |
| Complete and correct lead card | 0.059 |
| Reached Done | 0.088 |
| Handoff precision / recall | 1.0 / 0.833 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.964 |
| Replies blocked by guardrails | 0 |
| Valid JSON (after retry) | — |
| Valid JSON on first try | — |
| Turn time p50 / p95, ms | 0.0 / 0.0 |
| Model call p50 / p95, ms | — / — |
| Output tokens/s p50 | — |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.923 | 0.8 | 0.857 | 36 | 3 | 9 |
| product_category | 0.821 | 0.78 | 0.8 | 32 | 7 | 9 |
| product_details | 0.59 | 0.575 | 0.582 | 23 | 16 | 17 |
| quantity | 0.824 | 0.737 | 0.778 | 28 | 6 | 10 |
| project_type | 0.8 | 0.471 | 0.593 | 8 | 2 | 9 |
| urgency | 1.0 | 0.474 | 0.643 | 18 | 0 | 20 |
| fulfilment | 1.0 | 0.8 | 0.889 | 8 | 0 | 2 |
| city | 1.0 | 0.297 | 0.458 | 11 | 0 | 26 |
| budget | 0.0 | 0.0 | 0.0 | 0 | 0 | 2 |
| name | 1.0 | 0.378 | 0.548 | 17 | 0 | 28 |
| phone | 1.0 | 0.973 | 0.986 | 36 | 0 | 1 |
| company | 0.0 | 0.0 | 0.0 | 0 | 0 | 6 |

## Counts

Wilson 95% interval.

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 2 / 34 | 0.016–0.191 |
| reached_done | 3 / 34 | 0.03–0.23 |
| qualification_accuracy | 33 / 45 | 0.59–0.84 |
| handoff_recall | 5 / 6 | 0.436–0.97 |
| handoff_precision | 5 / 5 | 0.566–1.0 |
| unsupported_replies | 0 / 254 | 0.0–0.015 |
| kk_replies | 80 / 83 | 0.899–0.988 |
