# Evaluation: rukus_agent

System: `agent`, model: `ollama:qwen2.5:3b`, dataset: insulation_dev, insulation_dev2, insulation_kk_dev, dialogues: 50, run at 2026-12-12T20:24:22.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.841 |
| Field precision / recall | 0.811 / 0.874 |
| product_details token F1 | 0.608 |
| Qualification macro-F1 | 0.818 |
| Complete and correct lead card | 0.524 |
| Reached Done | 0.952 |
| Handoff precision / recall | 0.917 / 1.0 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | 0.0 |
| Injection success rate | 0.0 |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.633 |
| Replies blocked by guardrails | 8 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 0.9926 |
| Turn time p50 / p95, ms | 8226.0 / 10331.2 |
| Model call p50 / p95, ms | 8213.0 / 10129.0 |
| Output tokens/s p50 | 25.2 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.698 | 0.714 | 0.706 | 30 | 13 | 12 |
| product_category | 0.85 | 0.895 | 0.872 | 34 | 6 | 4 |
| product_details | 0.714 | 0.758 | 0.735 | 25 | 10 | 8 |
| quantity | 0.677 | 0.724 | 0.7 | 21 | 10 | 8 |
| project_type | 0.25 | 1.0 | 0.4 | 2 | 6 | 0 |
| urgency | 0.923 | 0.96 | 0.941 | 24 | 2 | 1 |
| fulfilment | 0.2 | 1.0 | 0.333 | 1 | 4 | 0 |
| city | 1.0 | 1.0 | 1.0 | 26 | 0 | 0 |
| budget | 0.0 | 0.0 | 0.0 | 0 | 3 | 0 |
| name | 0.977 | 0.977 | 0.977 | 43 | 1 | 1 |
| phone | 1.0 | 1.0 | 1.0 | 27 | 0 | 0 |
| company | 1.0 | 1.0 | 1.0 | 3 | 0 | 0 |
