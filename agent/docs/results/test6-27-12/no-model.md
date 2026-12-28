# Evaluation: rukus_no_model_insulation_test6

System: `no_model`, model: `none`, dataset: insulation_test6, dialogues: 72, run at 2026-12-26T22:42:00.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.735 |
| Field precision / recall | 0.907 / 0.618 |
| product_details token F1 | 0.115 |
| Qualification macro-F1 | 0.542 |
| Complete and correct lead card | 0.02 |
| Reached Done | 0.102 |
| Handoff precision / recall | 0.714 / 0.5 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.925 |
| Replies blocked by guardrails | 277 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 87.0 / 168.3 |
| Model call p50 / p95, ms | 1.0 / 1.0 |
| Output tokens/s p50 | 10000.0 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.98 | 0.71 | 0.824 | 49 | 1 | 20 |
| product_category | 0.904 | 0.712 | 0.797 | 47 | 5 | 19 |
| product_details | 0.667 | 0.103 | 0.179 | 6 | 3 | 52 |
| quantity | 0.787 | 0.627 | 0.698 | 37 | 10 | 22 |
| project_type | 0.5 | 0.375 | 0.429 | 6 | 6 | 10 |
| urgency | 0.963 | 0.912 | 0.937 | 52 | 2 | 5 |
| fulfilment | 0.688 | 1.0 | 0.815 | 11 | 5 | 0 |
| city | 0.981 | 0.836 | 0.903 | 51 | 1 | 10 |
| budget | 0.0 | 0.0 | 0.0 | 0 | 0 | 1 |
| name | 1.0 | 0.069 | 0.129 | 4 | 0 | 54 |
| phone | 1.0 | 1.0 | 1.0 | 58 | 0 | 0 |
| company | 0.0 | 0.0 | 0.0 | 0 | 0 | 5 |

## Counts

Wilson 95% interval.

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 1 / 49 | 0.004–0.107 |
| reached_done | 5 / 49 | 0.044–0.218 |
| qualification_accuracy | 44 / 69 | 0.52–0.741 |
| handoff_recall | 15 / 30 | 0.332–0.668 |
| handoff_precision | 15 / 21 | 0.5–0.862 |
| unsupported_replies | 0 / 313 | 0.0–0.012 |
| kk_replies | 111 / 120 | 0.864–0.96 |
