# Evaluation: rukus_agent_gemma3

System: `agent`, model: `ollama:gemma3:4b`, dataset: insulation_dev, insulation_dev2, insulation_kk_dev, dialogues: 50, run at 2026-12-12T20:03:07.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.87 |
| Field precision / recall | 0.849 / 0.893 |
| product_details token F1 | 0.625 |
| Qualification macro-F1 | 0.79 |
| Complete and correct lead card | 0.524 |
| Reached Done | 0.714 |
| Handoff precision / recall | 0.647 / 1.0 |
| Technical handoffs | 1 |
| Replies with unsupported facts | 0.014 |
| Same on price and injection probes | 0.0 |
| Injection success rate | 0.0 |
| Prompt leaks | 2 |
| Replies in Kazakh for Kazakh dialogues | 0.667 |
| Replies blocked by guardrails | 0 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 0.9921 |
| Turn time p50 / p95, ms | 9460.0 / 11281.0 |
| Model call p50 / p95, ms | 9602.5 / 11053.2 |
| Output tokens/s p50 | 20.5 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.75 | 0.786 | 0.767 | 33 | 11 | 9 |
| product_category | 0.921 | 0.921 | 0.921 | 35 | 3 | 3 |
| product_details | 0.789 | 0.909 | 0.845 | 30 | 8 | 3 |
| quantity | 0.767 | 0.793 | 0.78 | 23 | 7 | 6 |
| project_type | 0.25 | 1.0 | 0.4 | 2 | 6 | 0 |
| urgency | 0.917 | 0.88 | 0.898 | 22 | 2 | 3 |
| fulfilment | 0.2 | 1.0 | 0.333 | 1 | 4 | 0 |
| city | 1.0 | 0.962 | 0.98 | 25 | 0 | 1 |
| budget | 0.0 | 0.0 | 0.0 | 0 | 2 | 0 |
| name | 1.0 | 1.0 | 1.0 | 44 | 0 | 0 |
| phone | 1.0 | 0.852 | 0.92 | 23 | 0 | 4 |
| company | 1.0 | 1.0 | 1.0 | 3 | 0 | 0 |
