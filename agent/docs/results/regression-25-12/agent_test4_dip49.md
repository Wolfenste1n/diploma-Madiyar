# Evaluation: rukus_agent_qwen35_insulation_test4

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: insulation_test4, dialogues: 45, run at 2026-12-25T07:30:03.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.941 |
| Field precision / recall | 0.939 / 0.944 |
| product_details token F1 | 0.799 |
| Qualification macro-F1 | 0.929 |
| Complete and correct lead card | 0.706 |
| Reached Done | 0.853 |
| Handoff precision / recall | 1.0 / 1.0 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 1.0 |
| Replies blocked by guardrails | 7 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 6343.0 / 7709.8 |
| Model call p50 / p95, ms | 6294.5 / 7585.1 |
| Output tokens/s p50 | 26.6 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.933 | 0.933 | 0.933 | 42 | 3 | 3 |
| product_category | 0.976 | 1.0 | 0.988 | 41 | 1 | 0 |
| product_details | 0.854 | 0.875 | 0.864 | 35 | 6 | 5 |
| quantity | 0.949 | 0.974 | 0.961 | 37 | 2 | 1 |
| project_type | 0.688 | 0.647 | 0.667 | 11 | 5 | 6 |
| urgency | 0.974 | 1.0 | 0.987 | 38 | 1 | 0 |
| fulfilment | 1.0 | 0.9 | 0.947 | 9 | 0 | 1 |
| city | 0.892 | 0.892 | 0.892 | 33 | 4 | 4 |
| budget | 1.0 | 1.0 | 1.0 | 2 | 0 | 0 |
| name | 1.0 | 1.0 | 1.0 | 45 | 0 | 0 |
| phone | 1.0 | 1.0 | 1.0 | 37 | 0 | 0 |
| company | 1.0 | 1.0 | 1.0 | 6 | 0 | 0 |

## Counts

Wilson 95% interval.

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 24 / 34 | 0.538–0.832 |
| reached_done | 29 / 34 | 0.699–0.936 |
| qualification_accuracy | 43 / 45 | 0.852–0.988 |
| handoff_recall | 6 / 6 | 0.61–1.0 |
| handoff_precision | 6 / 6 | 0.61–1.0 |
| unsupported_replies | 0 / 257 | 0.0–0.015 |
| kk_replies | 83 / 83 | 0.956–1.0 |
