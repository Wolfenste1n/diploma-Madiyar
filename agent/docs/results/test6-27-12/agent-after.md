# Evaluation: rukus_agent_qwen35_insulation_test6

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: insulation_test6, dialogues: 72, run at 2026-12-26T22:42:41.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.875 |
| Field precision / recall | 0.897 / 0.854 |
| product_details token F1 | 0.783 |
| Qualification macro-F1 | 0.726 |
| Complete and correct lead card | 0.469 |
| Reached Done | 0.469 |
| Handoff precision / recall | 0.739 / 0.567 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.923 |
| Replies blocked by guardrails | 9 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 6117.0 / 7510.7 |
| Model call p50 / p95, ms | 6137.0 / 7412.1 |
| Output tokens/s p50 | 27.3 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.866 | 0.841 | 0.853 | 58 | 9 | 11 |
| product_category | 0.889 | 0.848 | 0.868 | 56 | 7 | 10 |
| product_details | 0.77 | 0.81 | 0.79 | 47 | 14 | 11 |
| quantity | 0.929 | 0.881 | 0.904 | 52 | 4 | 7 |
| project_type | 0.538 | 0.438 | 0.483 | 7 | 6 | 9 |
| urgency | 0.963 | 0.912 | 0.937 | 52 | 2 | 5 |
| fulfilment | 0.688 | 1.0 | 0.815 | 11 | 5 | 0 |
| city | 0.963 | 0.852 | 0.904 | 52 | 2 | 9 |
| budget | 0.5 | 1.0 | 0.667 | 1 | 1 | 0 |
| name | 0.978 | 0.776 | 0.865 | 45 | 1 | 13 |
| phone | 1.0 | 1.0 | 1.0 | 58 | 0 | 0 |
| company | 1.0 | 0.8 | 0.889 | 4 | 0 | 1 |

## Counts

Wilson 95% interval.

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 23 / 49 | 0.337–0.606 |
| reached_done | 23 / 49 | 0.337–0.606 |
| qualification_accuracy | 59 / 69 | 0.753–0.919 |
| handoff_recall | 17 / 30 | 0.392–0.726 |
| handoff_precision | 17 / 23 | 0.535–0.875 |
| unsupported_replies | 0 / 311 | 0.0–0.012 |
| kk_replies | 108 / 117 | 0.86–0.959 |
