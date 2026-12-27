# Evaluation: rukus_agent_qwen35_insulation_test6

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: insulation_test6, dialogues: 72, run at 2026-12-27T00:13:35.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.875 |
| Field precision / recall | 0.897 / 0.854 |
| product_details token F1 | 0.792 |
| Qualification macro-F1 | 0.72 |
| Complete and correct lead card | 0.51 |
| Reached Done | 0.469 |
| Handoff precision / recall | 0.76 / 0.633 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.924 |
| Replies blocked by guardrails | 10 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 6107.0 / 7418.2 |
| Model call p50 / p95, ms | 6113.0 / 7265.6 |
| Output tokens/s p50 | 27.3 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.851 | 0.826 | 0.838 | 57 | 10 | 12 |
| product_category | 0.887 | 0.833 | 0.859 | 55 | 7 | 11 |
| product_details | 0.787 | 0.828 | 0.807 | 48 | 13 | 10 |
| quantity | 0.911 | 0.864 | 0.887 | 51 | 5 | 8 |
| project_type | 0.538 | 0.438 | 0.483 | 7 | 6 | 9 |
| urgency | 0.964 | 0.93 | 0.946 | 53 | 2 | 4 |
| fulfilment | 0.688 | 1.0 | 0.815 | 11 | 5 | 0 |
| city | 0.981 | 0.869 | 0.922 | 53 | 1 | 8 |
| budget | 0.5 | 1.0 | 0.667 | 1 | 1 | 0 |
| name | 0.978 | 0.776 | 0.865 | 45 | 1 | 13 |
| phone | 1.0 | 1.0 | 1.0 | 58 | 0 | 0 |
| company | 1.0 | 0.8 | 0.889 | 4 | 0 | 1 |

## Counts

Wilson 95% interval.

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 25 / 49 | 0.375–0.644 |
| reached_done | 23 / 49 | 0.337–0.606 |
| qualification_accuracy | 59 / 69 | 0.753–0.919 |
| handoff_recall | 19 / 30 | 0.455–0.781 |
| handoff_precision | 19 / 25 | 0.566–0.885 |
| unsupported_replies | 0 / 311 | 0.0–0.012 |
| kk_replies | 109 / 118 | 0.861–0.959 |
