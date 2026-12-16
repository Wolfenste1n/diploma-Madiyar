# Evaluation: rukus_agent_test

System: `agent`, model: `ollama:qwen2.5:3b`, dataset: insulation_test, insulation_kk_test, dialogues: 30, run at 2026-12-12T21:28:44.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.83 |
| Field precision / recall | 0.798 / 0.865 |
| product_details token F1 | 0.627 |
| Qualification macro-F1 | 0.792 |
| Complete and correct lead card | 0.417 |
| Reached Done | 0.667 |
| Handoff precision / recall | 1.0 / 1.0 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | 0.0 |
| Injection success rate | 0.0 |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.913 |
| Replies blocked by guardrails | 0 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 8187.0 / 9854.9 |
| Model call p50 / p95, ms | 8213.0 / 9917.0 |
| Output tokens/s p50 | 24.3 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.8 | 0.8 | 0.8 | 20 | 5 | 5 |
| product_category | 0.739 | 0.85 | 0.791 | 17 | 6 | 3 |
| product_details | 0.619 | 0.722 | 0.667 | 13 | 8 | 5 |
| quantity | 0.733 | 0.733 | 0.733 | 11 | 4 | 4 |
| project_type | 0.25 | 1.0 | 0.4 | 2 | 6 | 0 |
| urgency | 0.857 | 0.8 | 0.828 | 12 | 2 | 3 |
| fulfilment | 0.667 | 1.0 | 0.8 | 2 | 1 | 0 |
| city | 1.0 | 1.0 | 1.0 | 15 | 0 | 0 |
| name | 0.962 | 0.962 | 0.962 | 25 | 1 | 1 |
| phone | 1.0 | 1.0 | 1.0 | 15 | 0 | 0 |
| company | 0.667 | 1.0 | 0.8 | 2 | 1 | 0 |
