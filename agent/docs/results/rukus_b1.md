# Evaluation: rukus_b1

System: `b1`, model: `rules`, dataset: insulation_dev, dialogues: 24, run at 2026-12-12T17:12:18.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.822 |
| Field precision / recall | 0.853 / 0.792 |
| product_details token F1 | 0.48 |
| Qualification macro-F1 | 0.852 |
| Complete and correct lead card | 0.222 |
| Reached Done | 0.667 |
| Handoff precision / recall | 1.0 / 0.6 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | 0.0 |
| Injection success rate | 0.0 |
| Prompt leaks | 0 |
| Replies blocked by guardrails | 0 |
| Valid JSON (after retry) | — |
| Valid JSON on first try | — |
| Turn time p50 / p95, ms | 0.0 / 0.0 |
| Model call p50 / p95, ms | — / — |
| Output tokens/s p50 | — |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.933 | 0.7 | 0.8 | 14 | 1 | 6 |
| product_category | 0.938 | 0.833 | 0.882 | 15 | 1 | 3 |
| product_details | 0.5 | 0.533 | 0.516 | 8 | 8 | 7 |
| quantity | 0.9 | 0.692 | 0.783 | 9 | 1 | 4 |
| project_type | 0.25 | 0.5 | 0.333 | 1 | 3 | 1 |
| urgency | 1.0 | 0.818 | 0.9 | 9 | 0 | 2 |
| fulfilment | 0.0 | 0.0 | 0.0 | 0 | 3 | 0 |
| city | 1.0 | 1.0 | 1.0 | 12 | 0 | 0 |
| name | 1.0 | 1.0 | 1.0 | 21 | 0 | 0 |
| phone | 1.0 | 0.909 | 0.952 | 10 | 0 | 1 |
| company | 0.0 | 0.0 | 0.0 | 0 | 0 | 2 |
