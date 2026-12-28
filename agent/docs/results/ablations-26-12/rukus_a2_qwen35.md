# Evaluation: rukus_a2_qwen35_insulation_test5

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: insulation_test5, dialogues: 195, run at 2026-12-26T17:17:32.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.769 |
| Field precision / recall | 0.855 / 0.698 |
| product_details token F1 | 0.724 |
| Qualification macro-F1 | 0.804 |
| Complete and correct lead card | 0.374 |
| Reached Done | 0.653 |
| Handoff precision / recall | 0.222 / 0.444 |
| Technical handoffs | 22 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.942 |
| Replies blocked by guardrails | 24 |
| Valid JSON (after retry) | 0.9714 |
| Valid JSON on first try | 0.9233 |
| Turn time p50 / p95, ms | 5279.0 / 9105.5 |
| Model call p50 / p95, ms | 5295.0 / 7212.6 |
| Output tokens/s p50 | 27.6 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.79 | 0.733 | 0.761 | 132 | 35 | 48 |
| product_category | 0.812 | 0.75 | 0.78 | 117 | 27 | 39 |
| product_details | 0.833 | 0.784 | 0.808 | 120 | 24 | 33 |
| quantity | 0.87 | 0.784 | 0.825 | 120 | 18 | 33 |
| project_type | 0.133 | 0.267 | 0.178 | 4 | 26 | 11 |
| urgency | 0.952 | 0.8 | 0.87 | 120 | 6 | 30 |
| fulfilment | 0.889 | 0.667 | 0.762 | 24 | 3 | 12 |
| city | 0.965 | 0.74 | 0.838 | 111 | 4 | 39 |
| name | 0.5 | 0.08 | 0.138 | 12 | 12 | 138 |
| phone | 1.0 | 1.0 | 1.0 | 153 | 0 | 0 |
| company | 0.0 | 0.0 | 0.0 | 0 | 0 | 12 |

## Counts

Wilson 95% interval, first repeat only (repeats are not independent dialogues).

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 19 / 49 | 0.264–0.528 |
| reached_done | 36 / 49 | 0.597–0.838 |
| qualification_accuracy | 51 / 60 | 0.739–0.919 |
| handoff_recall | 2 / 6 | 0.097–0.7 |
| handoff_precision | 2 / 9 | 0.063–0.547 |
| unsupported_replies | 0 / 295 | 0.0–0.013 |
| kk_replies | 146 / 154 | 0.901–0.973 |

## 3 repeats

| Metric | Mean | Min | Max |
|---|---|---|---|
| Field F1 | 0.769 | 0.755 | 0.79 |
| Qualification macro-F1 | 0.805 | 0.782 | 0.827 |
| Complete lead card | 0.374 | 0.367 | 0.388 |
| Reached Done | 0.653 | 0.592 | 0.735 |
| Handoff recall | 0.444 | 0.333 | 0.667 |
| Handoff precision | 0.224 | 0.143 | 0.308 |
| Unsupported facts in replies | 0.0 | 0.0 | 0.0 |
| Turn p95, ms | 8899.5 | 8331.8 | 9823.5 |
