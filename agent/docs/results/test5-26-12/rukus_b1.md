# Evaluation: rukus_b1_insulation_test5

System: `b1`, model: `rules`, dataset: insulation_test5, dialogues: 65, run at 2026-12-25T20:27:17.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.632 |
| Field precision / recall | 0.755 / 0.544 |
| product_details token F1 | 0.435 |
| Qualification macro-F1 | 0.542 |
| Complete and correct lead card | 0.041 |
| Reached Done | 0.163 |
| Handoff precision / recall | 0.5 / 0.167 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.794 |
| Replies blocked by guardrails | 0 |
| Valid JSON (after retry) | — |
| Valid JSON on first try | — |
| Turn time p50 / p95, ms | 1.0 / 2.0 |
| Model call p50 / p95, ms | — / — |
| Output tokens/s p50 | — |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.816 | 0.517 | 0.633 | 31 | 7 | 29 |
| product_category | 0.614 | 0.519 | 0.562 | 27 | 17 | 25 |
| product_details | 0.455 | 0.392 | 0.421 | 20 | 24 | 31 |
| quantity | 0.822 | 0.725 | 0.771 | 37 | 8 | 14 |
| project_type | 0.0 | 0.0 | 0.0 | 0 | 9 | 5 |
| urgency | 0.88 | 0.44 | 0.587 | 22 | 3 | 28 |
| fulfilment | 1.0 | 0.583 | 0.737 | 7 | 0 | 5 |
| city | 0.976 | 0.8 | 0.879 | 40 | 1 | 10 |
| name | 0.2 | 0.04 | 0.067 | 2 | 8 | 48 |
| phone | 1.0 | 1.0 | 1.0 | 51 | 0 | 0 |
| company | 0.0 | 0.0 | 0.0 | 0 | 0 | 4 |

## Counts

Wilson 95% interval.

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 2 / 49 | 0.011–0.137 |
| reached_done | 8 / 49 | 0.085–0.29 |
| qualification_accuracy | 33 / 60 | 0.425–0.669 |
| handoff_recall | 1 / 6 | 0.03–0.564 |
| handoff_precision | 1 / 2 | 0.095–0.905 |
| unsupported_replies | 0 / 304 | 0.0–0.012 |
| kk_replies | 127 / 160 | 0.725–0.849 |
