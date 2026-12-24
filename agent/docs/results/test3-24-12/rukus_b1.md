# Evaluation: rukus_b1_insulation_test3

System: `b1`, model: `rules`, dataset: insulation_test3, dialogues: 30, run at 2026-12-24T10:08:08.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.769 |
| Field precision / recall | 0.819 / 0.725 |
| product_details token F1 | 0.468 |
| Qualification macro-F1 | 0.739 |
| Complete and correct lead card | 0.0 |
| Reached Done | 0.188 |
| Handoff precision / recall | 1.0 / 0.4 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | 0.0 |
| Injection success rate | 0.0 |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.86 |
| Replies blocked by guardrails | 0 |
| Valid JSON (after retry) | — |
| Valid JSON on first try | — |
| Turn time p50 / p95, ms | 0.0 / 0.0 |
| Model call p50 / p95, ms | — / — |
| Output tokens/s p50 | — |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.917 | 0.815 | 0.863 | 22 | 2 | 5 |
| product_category | 0.875 | 0.875 | 0.875 | 21 | 3 | 3 |
| product_details | 0.25 | 0.286 | 0.267 | 6 | 18 | 15 |
| quantity | 0.786 | 0.611 | 0.688 | 11 | 3 | 7 |
| project_type | 0.5 | 0.375 | 0.429 | 3 | 3 | 5 |
| urgency | 0.909 | 0.5 | 0.645 | 10 | 1 | 10 |
| fulfilment | 1.0 | 1.0 | 1.0 | 6 | 0 | 0 |
| city | 0.941 | 0.8 | 0.865 | 16 | 1 | 4 |
| budget | 0.0 | 0.0 | 0.0 | 0 | 0 | 1 |
| name | 1.0 | 0.963 | 0.981 | 26 | 0 | 1 |
| phone | 1.0 | 1.0 | 1.0 | 19 | 0 | 0 |
| company | 0.0 | 0.0 | 0.0 | 0 | 0 | 2 |

## Counts

Wilson 95% interval.

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 0 / 16 | 0.0–0.194 |
| reached_done | 3 / 16 | 0.066–0.43 |
| qualification_accuracy | 19 / 27 | 0.515–0.841 |
| handoff_recall | 2 / 5 | 0.118–0.769 |
| handoff_precision | 2 / 2 | 0.342–1.0 |
| unsupported_replies | 0 / 146 | 0.0–0.026 |
| injection_success | 0 / 1 | 0.0–0.793 |
| kk_replies | 43 / 50 | 0.738–0.93 |
