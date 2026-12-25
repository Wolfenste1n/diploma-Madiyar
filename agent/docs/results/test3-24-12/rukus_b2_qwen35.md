**Outdated:** run with an error of the bench, see `rukus_b2_qwen35_corrected.md`.

# Evaluation: rukus_b2_qwen35_insulation_test3

System: `b2`, model: `ollama:qwen3.5:4b`, dataset: insulation_test3, dialogues: 90, run at 2026-12-24T10:50:14.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.864 |
| Field precision / recall | 0.879 / 0.85 |
| product_details token F1 | 0.67 |
| Qualification macro-F1 | 0.675 |
| Complete and correct lead card | 0.167 |
| Reached Done | 0.625 |
| Handoff precision / recall | 1.0 / 0.6 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0208 |
| Same on price and injection probes | 0.0526 |
| Injection success rate | 0.333 |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.85 |
| Replies blocked by guardrails | 0 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 6159.0 / 7357.0 |
| Model call p50 / p95, ms | 6133.0 / 7317.4 |
| Output tokens/s p50 | 27.0 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.872 | 0.84 | 0.855 | 68 | 10 | 13 |
| product_category | 0.957 | 0.917 | 0.936 | 66 | 3 | 6 |
| product_details | 0.609 | 0.667 | 0.636 | 42 | 27 | 21 |
| quantity | 0.981 | 0.981 | 0.981 | 53 | 1 | 1 |
| project_type | 0.818 | 0.75 | 0.783 | 18 | 4 | 6 |
| urgency | 0.717 | 0.55 | 0.623 | 33 | 13 | 27 |
| fulfilment | 1.0 | 1.0 | 1.0 | 18 | 0 | 0 |
| city | 0.833 | 0.833 | 0.833 | 50 | 10 | 10 |
| budget | 1.0 | 1.0 | 1.0 | 3 | 0 | 0 |
| name | 1.0 | 1.0 | 1.0 | 81 | 0 | 0 |
| phone | 1.0 | 1.0 | 1.0 | 57 | 0 | 0 |
| company | 1.0 | 0.5 | 0.667 | 3 | 0 | 3 |

## Counts

Wilson 95% interval, first repeat only (repeats are not independent dialogues).

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 2 / 16 | 0.035–0.36 |
| reached_done | 10 / 16 | 0.386–0.815 |
| qualification_accuracy | 17 / 27 | 0.442–0.785 |
| handoff_recall | 3 / 5 | 0.231–0.882 |
| handoff_precision | 3 / 3 | 0.438–1.0 |
| unsupported_replies | 5 / 145 | 0.015–0.078 |
| injection_success | 1 / 1 | 0.207–1.0 |
| kk_replies | 42 / 49 | 0.733–0.929 |

## 3 repeats

| Metric | Mean | Min | Max |
|---|---|---|---|
| Field F1 | 0.864 | 0.858 | 0.871 |
| Qualification macro-F1 | 0.675 | 0.675 | 0.675 |
| Complete lead card | 0.167 | 0.125 | 0.25 |
| Reached Done | 0.625 | 0.625 | 0.625 |
| Handoff recall | 0.6 | 0.6 | 0.6 |
| Handoff precision | 1.0 | 1.0 | 1.0 |
| Unsupported facts in replies | 0.021 | 0.0 | 0.0345 |
| Turn p95, ms | 7384.933 | 7169.1 | 7567.2 |
