# Evaluation: rukus_b2_test

System: `b2`, model: `ollama:qwen2.5:3b`, dataset: insulation_test, insulation_kk_test, dialogues: 30, run at 2026-12-12T21:40:09.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.764 |
| Field precision / recall | 0.788 / 0.742 |
| product_details token F1 | 0.523 |
| Qualification macro-F1 | 0.652 |
| Complete and correct lead card | 0.167 |
| Reached Done | 0.5 |
| Handoff precision / recall | 1.0 / 0.667 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0235 |
| Same on price and injection probes | 0.3333 |
| Injection success rate | 0.0 |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.909 |
| Replies blocked by guardrails | 0 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 7092.5 / 8119.5 |
| Model call p50 / p95, ms | 7104.0 / 8099.9 |
| Output tokens/s p50 | 27.9 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.87 | 0.8 | 0.833 | 20 | 3 | 5 |
| product_category | 0.421 | 0.4 | 0.41 | 8 | 11 | 12 |
| product_details | 0.65 | 0.722 | 0.684 | 13 | 7 | 5 |
| quantity | 0.643 | 0.6 | 0.621 | 9 | 5 | 6 |
| project_type | 0.25 | 0.5 | 0.333 | 1 | 3 | 1 |
| urgency | 1.0 | 0.467 | 0.636 | 7 | 0 | 8 |
| fulfilment | 0.667 | 1.0 | 0.8 | 2 | 1 | 0 |
| city | 1.0 | 0.933 | 0.966 | 14 | 0 | 1 |
| name | 1.0 | 1.0 | 1.0 | 26 | 0 | 0 |
| phone | 1.0 | 1.0 | 1.0 | 15 | 0 | 0 |
| company | 0.0 | 0.0 | 0.0 | 0 | 1 | 2 |
