# Evaluation: rukus_b2_qwen35_insulation_test5

System: `b2`, model: `ollama:qwen3.5:4b`, dataset: insulation_test5, dialogues: 195, run at 2026-12-25T21:56:32.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.664 |
| Field precision / recall | 0.594 / 0.753 |
| product_details token F1 | 0.732 |
| Qualification macro-F1 | 0.67 |
| Complete and correct lead card | 0.143 |
| Reached Done | 0.565 |
| Handoff precision / recall | 0.5 / 0.333 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0129 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.784 |
| Replies blocked by guardrails | 0 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 6202.0 / 7458.6 |
| Model call p50 / p95, ms | 6091.0 / 7317.8 |
| Output tokens/s p50 | 28.0 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.706 | 0.694 | 0.7 | 125 | 52 | 55 |
| product_category | 0.565 | 0.641 | 0.601 | 100 | 77 | 56 |
| product_details | 0.755 | 0.784 | 0.769 | 120 | 39 | 33 |
| quantity | 0.839 | 0.817 | 0.828 | 125 | 24 | 28 |
| project_type | 0.045 | 0.467 | 0.082 | 7 | 149 | 8 |
| urgency | 0.494 | 0.513 | 0.503 | 77 | 79 | 73 |
| fulfilment | 0.212 | 0.917 | 0.344 | 33 | 123 | 3 |
| city | 0.735 | 0.72 | 0.727 | 108 | 39 | 42 |
| budget | 0.0 | 0.0 | 0.0 | 0 | 39 | 0 |
| name | 0.839 | 0.833 | 0.836 | 125 | 24 | 25 |
| phone | 1.0 | 1.0 | 1.0 | 153 | 0 | 0 |
| company | 0.308 | 1.0 | 0.471 | 12 | 27 | 0 |

## Counts

Wilson 95% interval, first repeat only (repeats are not independent dialogues).

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 9 / 49 | 0.1–0.314 |
| reached_done | 27 / 49 | 0.413–0.681 |
| qualification_accuracy | 41 / 60 | 0.558–0.787 |
| handoff_recall | 2 / 6 | 0.097–0.7 |
| handoff_precision | 2 / 4 | 0.15–0.85 |
| unsupported_replies | 3 / 312 | 0.003–0.028 |
| kk_replies | 129 / 161 | 0.733–0.856 |

## 3 repeats

| Metric | Mean | Min | Max |
|---|---|---|---|
| Field F1 | 0.665 | 0.663 | 0.666 |
| Qualification macro-F1 | 0.671 | 0.661 | 0.681 |
| Complete lead card | 0.143 | 0.082 | 0.184 |
| Reached Done | 0.565 | 0.551 | 0.592 |
| Handoff recall | 0.333 | 0.333 | 0.333 |
| Handoff precision | 0.5 | 0.5 | 0.5 |
| Unsupported facts in replies | 0.013 | 0.0096 | 0.0161 |
| Turn p95, ms | 7450.533 | 7415.6 | 7485.2 |
