# Evaluation: rukus_agent_qwen35_insulation_test6

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: insulation_test6, dialogues: 72, run at 2026-12-27T01:13:47.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.87 |
| Field precision / recall | 0.892 / 0.848 |
| product_details token F1 | 0.799 |
| Qualification macro-F1 | 0.736 |
| Complete and correct lead card | 0.449 |
| Reached Done | 0.469 |
| Handoff precision / recall | 0.75 / 0.6 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.923 |
| Replies blocked by guardrails | 5 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 6066.0 / 7451.5 |
| Model call p50 / p95, ms | 6117.0 / 7354.0 |
| Output tokens/s p50 | 27.5 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.821 | 0.797 | 0.809 | 55 | 12 | 14 |
| product_category | 0.889 | 0.848 | 0.868 | 56 | 7 | 10 |
| product_details | 0.783 | 0.81 | 0.797 | 47 | 13 | 11 |
| quantity | 0.911 | 0.864 | 0.887 | 51 | 5 | 8 |
| project_type | 0.538 | 0.438 | 0.483 | 7 | 6 | 9 |
| urgency | 0.963 | 0.912 | 0.937 | 52 | 2 | 5 |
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
| lead_complete | 22 / 49 | 0.319–0.587 |
| reached_done | 23 / 49 | 0.337–0.606 |
| qualification_accuracy | 60 / 69 | 0.77–0.93 |
| handoff_recall | 18 / 30 | 0.423–0.754 |
| handoff_precision | 18 / 24 | 0.551–0.88 |
| unsupported_replies | 0 / 311 | 0.0–0.012 |
| kk_replies | 108 / 117 | 0.86–0.959 |
