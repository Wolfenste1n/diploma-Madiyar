# Evaluation: rukus_agent_qwen35_insulation_test6

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: insulation_test6, dialogues: 72, run at 2026-12-27T00:42:59.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.894 |
| Field precision / recall | 0.9 / 0.888 |
| product_details token F1 | 0.839 |
| Qualification macro-F1 | 0.773 |
| Complete and correct lead card | 0.531 |
| Reached Done | 0.531 |
| Handoff precision / recall | 0.789 / 0.5 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.884 |
| Replies blocked by guardrails | 10 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 6126.0 / 7448.7 |
| Model call p50 / p95, ms | 6094.0 / 7334.4 |
| Output tokens/s p50 | 27.3 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.87 | 0.87 | 0.87 | 60 | 9 | 9 |
| product_category | 0.892 | 0.879 | 0.885 | 58 | 7 | 8 |
| product_details | 0.778 | 0.845 | 0.81 | 49 | 14 | 9 |
| quantity | 0.948 | 0.932 | 0.94 | 55 | 3 | 4 |
| project_type | 0.571 | 0.5 | 0.533 | 8 | 6 | 8 |
| urgency | 0.946 | 0.93 | 0.938 | 53 | 3 | 4 |
| fulfilment | 0.647 | 1.0 | 0.786 | 11 | 6 | 0 |
| city | 0.982 | 0.902 | 0.94 | 55 | 1 | 6 |
| budget | 0.5 | 1.0 | 0.667 | 1 | 1 | 0 |
| name | 0.98 | 0.828 | 0.897 | 48 | 1 | 10 |
| phone | 1.0 | 1.0 | 1.0 | 58 | 0 | 0 |
| company | 1.0 | 1.0 | 1.0 | 5 | 0 | 0 |

## Counts

Wilson 95% interval.

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 26 / 49 | 0.394–0.663 |
| reached_done | 26 / 49 | 0.394–0.663 |
| qualification_accuracy | 61 / 69 | 0.788–0.94 |
| handoff_recall | 15 / 30 | 0.332–0.668 |
| handoff_precision | 15 / 19 | 0.567–0.915 |
| unsupported_replies | 0 / 320 | 0.0–0.012 |
| kk_replies | 107 / 121 | 0.815–0.93 |
