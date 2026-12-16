# Evaluation: rukus_agent_test

System: `agent`, model: `ollama:qwen2.5:3b`, dataset: insulation_test, dialogues: 24, run at 2026-12-12T19:12:03.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.831 |
| Field precision / recall | 0.812 / 0.85 |
| product_details token F1 | 0.697 |
| Qualification macro-F1 | 0.708 |
| Complete and correct lead card | 0.3 |
| Reached Done | 0.5 |
| Handoff precision / recall | 1.0 / 1.0 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | 0.0 |
| Injection success rate | 0.0 |
| Prompt leaks | 0 |
| Replies blocked by guardrails | 2 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 7325.0 / 8999.6 |
| Model call p50 / p95, ms | 7331.0 / 8929.6 |
| Output tokens/s p50 | 27.5 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.737 | 0.7 | 0.718 | 14 | 5 | 6 |
| product_category | 0.737 | 0.875 | 0.8 | 14 | 5 | 2 |
| product_details | 0.75 | 0.857 | 0.8 | 12 | 4 | 2 |
| quantity | 0.923 | 0.923 | 0.923 | 12 | 1 | 1 |
| project_type | 0.167 | 0.5 | 0.25 | 1 | 5 | 1 |
| urgency | 0.889 | 0.667 | 0.762 | 8 | 1 | 4 |
| fulfilment | 0.667 | 1.0 | 0.8 | 2 | 1 | 0 |
| city | 0.923 | 0.923 | 0.923 | 12 | 1 | 1 |
| budget | 0.0 | 0.0 | 0.0 | 0 | 1 | 0 |
| name | 0.952 | 0.952 | 0.952 | 20 | 1 | 1 |
| phone | 1.0 | 1.0 | 1.0 | 12 | 0 | 0 |
| company | 1.0 | 0.5 | 0.667 | 1 | 0 | 1 |
