# Evaluation: rukus_no_model_insulation_test4

System: `no_model`, model: `none`, dataset: insulation_test4, dialogues: 45, run at 2026-12-25T00:01:48.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.726 |
| Field precision / recall | 0.938 / 0.593 |
| product_details token F1 | 0.062 |
| Qualification macro-F1 | 0.686 |
| Complete and correct lead card | 0.0 |
| Reached Done | 0.5 |
| Handoff precision / recall | 0.5 / 1.0 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.963 |
| Replies blocked by guardrails | 213 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 81.0 / 153.4 |
| Model call p50 / p95, ms | 1.0 / 1.0 |
| Output tokens/s p50 | 10000.0 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.971 | 0.756 | 0.85 | 34 | 1 | 11 |
| product_category | 0.972 | 0.854 | 0.909 | 35 | 1 | 6 |
| product_details | 1.0 | 0.075 | 0.14 | 3 | 0 | 37 |
| quantity | 0.839 | 0.684 | 0.754 | 26 | 5 | 12 |
| project_type | 0.688 | 0.647 | 0.667 | 11 | 5 | 6 |
| urgency | 0.941 | 0.842 | 0.889 | 32 | 2 | 6 |
| fulfilment | 1.0 | 0.7 | 0.824 | 7 | 0 | 3 |
| city | 1.0 | 0.27 | 0.426 | 10 | 0 | 27 |
| budget | 0.0 | 0.0 | 0.0 | 0 | 0 | 2 |
| name | 1.0 | 0.356 | 0.525 | 16 | 0 | 29 |
| phone | 1.0 | 1.0 | 1.0 | 37 | 0 | 0 |
| company | 0.0 | 0.0 | 0.0 | 0 | 0 | 6 |

## Counts

Wilson 95% interval.

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 0 / 34 | 0.0–0.102 |
| reached_done | 17 / 34 | 0.341–0.659 |
| qualification_accuracy | 34 / 45 | 0.613–0.858 |
| handoff_recall | 6 / 6 | 0.61–1.0 |
| handoff_precision | 6 / 12 | 0.254–0.746 |
| unsupported_replies | 0 / 244 | 0.0–0.016 |
| kk_replies | 78 / 81 | 0.897–0.987 |
