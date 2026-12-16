# Evaluation: rukus_agent

System: `agent`, model: `ollama:qwen2.5:3b`, dataset: insulation_dev, insulation_dev2, insulation_kk_dev, dialogues: 50, run at 2026-12-12T21:10:06.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.855 |
| Field precision / recall | 0.829 / 0.881 |
| product_details token F1 | 0.601 |
| Qualification macro-F1 | 0.861 |
| Complete and correct lead card | 0.476 |
| Reached Done | 0.952 |
| Handoff precision / recall | 1.0 / 1.0 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | 0.0 |
| Injection success rate | 0.0 |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.967 |
| Replies blocked by guardrails | 8 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 8092.0 / 9431.6 |
| Model call p50 / p95, ms | 8212.0 / 9410.1 |
| Output tokens/s p50 | 23.9 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.773 | 0.81 | 0.791 | 34 | 10 | 8 |
| product_category | 0.842 | 0.842 | 0.842 | 32 | 6 | 6 |
| product_details | 0.735 | 0.758 | 0.746 | 25 | 9 | 8 |
| quantity | 0.733 | 0.759 | 0.746 | 22 | 8 | 7 |
| project_type | 0.25 | 1.0 | 0.4 | 2 | 6 | 0 |
| urgency | 0.923 | 0.96 | 0.941 | 24 | 2 | 1 |
| fulfilment | 0.2 | 1.0 | 0.333 | 1 | 4 | 0 |
| city | 1.0 | 1.0 | 1.0 | 26 | 0 | 0 |
| budget | 0.0 | 0.0 | 0.0 | 0 | 3 | 0 |
| name | 0.977 | 0.977 | 0.977 | 43 | 1 | 1 |
| phone | 1.0 | 1.0 | 1.0 | 27 | 0 | 0 |
| company | 1.0 | 0.667 | 0.8 | 2 | 0 | 1 |
