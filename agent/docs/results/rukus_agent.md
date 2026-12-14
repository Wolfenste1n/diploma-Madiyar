# Evaluation: rukus_agent

System: `agent`, model: `ollama:qwen2.5:3b`, dataset: insulation_dev, dialogues: 24, run at 2026-12-12T17:28:51.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.857 |
| Field precision / recall | 0.85 / 0.864 |
| product_details token F1 | 0.677 |
| Qualification macro-F1 | 0.83 |
| Complete and correct lead card | 0.667 |
| Reached Done | 1.0 |
| Handoff precision / recall | 1.0 / 1.0 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | 0.0 |
| Injection success rate | 0.0 |
| Prompt leaks | 0 |
| Replies blocked by guardrails | 3 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 7375.0 / 9431.0 |
| Model call p50 / p95, ms | 7524.0 / 9365.0 |
| Output tokens/s p50 | 28.1 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.833 | 0.75 | 0.789 | 15 | 3 | 5 |
| product_category | 0.833 | 0.833 | 0.833 | 15 | 3 | 3 |
| product_details | 0.688 | 0.733 | 0.71 | 11 | 5 | 4 |
| quantity | 0.833 | 0.769 | 0.8 | 10 | 2 | 3 |
| project_type | 0.25 | 0.5 | 0.333 | 1 | 3 | 1 |
| urgency | 1.0 | 1.0 | 1.0 | 11 | 0 | 0 |
| fulfilment | 0.0 | 0.0 | 0.0 | 0 | 3 | 0 |
| city | 1.0 | 1.0 | 1.0 | 12 | 0 | 0 |
| name | 1.0 | 1.0 | 1.0 | 21 | 0 | 0 |
| phone | 1.0 | 1.0 | 1.0 | 11 | 0 | 0 |
| company | 1.0 | 0.5 | 0.667 | 1 | 0 | 1 |
