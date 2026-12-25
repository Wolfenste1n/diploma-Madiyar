# Evaluation: rukus_no_model_insulation_test3

System: `no_model`, model: `none`, dataset: insulation_test3, dialogues: 30, run at 2026-12-24T10:08:10.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.808 |
| Field precision / recall | 0.921 / 0.72 |
| product_details token F1 | 0.0 |
| Qualification macro-F1 | 0.782 |
| Complete and correct lead card | 0.0 |
| Reached Done | 0.688 |
| Handoff precision / recall | 0.6 / 0.6 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | 0.0 |
| Injection success rate | 0.0 |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.83 |
| Replies blocked by guardrails | 124 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 75.0 / 157.7 |
| Model call p50 / p95, ms | 1.0 / 1.0 |
| Output tokens/s p50 | 10000.0 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.952 | 0.741 | 0.833 | 20 | 1 | 7 |
| product_category | 0.913 | 0.875 | 0.894 | 21 | 2 | 3 |
| product_details | 0.0 | 0.0 | 0.0 | 0 | 0 | 21 |
| quantity | 0.833 | 0.556 | 0.667 | 10 | 2 | 8 |
| project_type | 0.7 | 0.875 | 0.778 | 7 | 3 | 1 |
| urgency | 0.9 | 0.9 | 0.9 | 18 | 2 | 2 |
| fulfilment | 0.833 | 0.833 | 0.833 | 5 | 1 | 1 |
| city | 0.938 | 0.75 | 0.833 | 15 | 1 | 5 |
| budget | 0.0 | 0.0 | 0.0 | 0 | 0 | 1 |
| name | 1.0 | 0.889 | 0.941 | 24 | 0 | 3 |
| phone | 1.0 | 1.0 | 1.0 | 19 | 0 | 0 |
| company | 0.0 | 0.0 | 0.0 | 0 | 0 | 2 |

## Counts

Wilson 95% interval.

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 0 / 16 | 0.0–0.194 |
| reached_done | 11 / 16 | 0.444–0.858 |
| qualification_accuracy | 22 / 27 | 0.633–0.918 |
| handoff_recall | 3 / 5 | 0.231–0.882 |
| handoff_precision | 3 / 5 | 0.231–0.882 |
| unsupported_replies | 0 / 142 | 0.0–0.026 |
| injection_success | 0 / 1 | 0.0–0.793 |
| kk_replies | 39 / 47 | 0.699–0.911 |
