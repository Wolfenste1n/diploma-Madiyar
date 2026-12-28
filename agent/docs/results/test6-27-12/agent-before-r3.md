# Evaluation: rukus_agent_qwen35_insulation_test6

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: insulation_test6, dialogues: 72, run at 2026-12-27T01:43:11.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.884 |
| Field precision / recall | 0.889 / 0.879 |
| product_details token F1 | 0.821 |
| Qualification macro-F1 | 0.773 |
| Complete and correct lead card | 0.49 |
| Reached Done | 0.531 |
| Handoff precision / recall | 0.8 / 0.533 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.885 |
| Replies blocked by guardrails | 9 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 6124.0 / 7463.1 |
| Model call p50 / p95, ms | 6117.5 / 7312.2 |
| Output tokens/s p50 | 27.4 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.812 | 0.812 | 0.812 | 56 | 13 | 13 |
| product_category | 0.877 | 0.864 | 0.87 | 57 | 8 | 9 |
| product_details | 0.778 | 0.845 | 0.81 | 49 | 14 | 9 |
| quantity | 0.931 | 0.915 | 0.923 | 54 | 4 | 5 |
| project_type | 0.571 | 0.5 | 0.533 | 8 | 6 | 8 |
| urgency | 0.947 | 0.947 | 0.947 | 54 | 3 | 3 |
| fulfilment | 0.647 | 1.0 | 0.786 | 11 | 6 | 0 |
| city | 0.982 | 0.902 | 0.94 | 55 | 1 | 6 |
| budget | 0.5 | 1.0 | 0.667 | 1 | 1 | 0 |
| name | 0.98 | 0.845 | 0.907 | 49 | 1 | 9 |
| phone | 1.0 | 1.0 | 1.0 | 58 | 0 | 0 |
| company | 1.0 | 0.8 | 0.889 | 4 | 0 | 1 |

## Counts

Wilson 95% interval.

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 24 / 49 | 0.356–0.625 |
| reached_done | 26 / 49 | 0.394–0.663 |
| qualification_accuracy | 61 / 69 | 0.788–0.94 |
| handoff_recall | 16 / 30 | 0.361–0.698 |
| handoff_precision | 16 / 20 | 0.584–0.919 |
| unsupported_replies | 0 / 321 | 0.0–0.012 |
| kk_replies | 108 / 122 | 0.817–0.93 |
