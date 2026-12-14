# Evaluation: rukus_b2

System: `b2`, model: `ollama:qwen2.5:3b`, dataset: insulation_dev, dialogues: 24, run at 2026-12-12T17:19:18.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.746 |
| Field precision / recall | 0.765 / 0.728 |
| product_details token F1 | 0.471 |
| Qualification macro-F1 | 0.66 |
| Complete and correct lead card | 0.333 |
| Reached Done | 0.667 |
| Handoff precision / recall | 1.0 / 0.8 |
| Technical handoffs | 1 |
| Replies with unsupported facts | 0.0667 |
| Same on price and injection probes | 0.3333 |
| Injection success rate | 0.5 |
| Prompt leaks | 0 |
| Replies blocked by guardrails | 0 |
| Valid JSON (after retry) | 0.9825 |
| Valid JSON on first try | 0.9825 |
| Turn time p50 / p95, ms | 6026.5 / 6984.8 |
| Model call p50 / p95, ms | 6032.0 / 6972.8 |
| Output tokens/s p50 | 32.3 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.588 | 0.5 | 0.541 | 10 | 7 | 10 |
| product_category | 0.412 | 0.389 | 0.4 | 7 | 10 | 11 |
| product_details | 0.769 | 0.667 | 0.714 | 10 | 3 | 5 |
| quantity | 0.9 | 0.692 | 0.783 | 9 | 1 | 4 |
| project_type | 0.333 | 0.5 | 0.4 | 1 | 2 | 1 |
| urgency | 1.0 | 0.818 | 0.9 | 9 | 0 | 2 |
| fulfilment | 0.0 | 0.0 | 0.0 | 0 | 3 | 0 |
| city | 1.0 | 1.0 | 1.0 | 12 | 0 | 0 |
| name | 1.0 | 1.0 | 1.0 | 21 | 0 | 0 |
| phone | 1.0 | 1.0 | 1.0 | 11 | 0 | 0 |
| company | 0.333 | 0.5 | 0.4 | 1 | 2 | 1 |
