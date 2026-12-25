# Evaluation: rukus_b2_qwen35_insulation_test4

System: `b2`, model: `ollama:qwen3.5:4b`, dataset: insulation_test4, dialogues: 135, run at 2026-12-25T02:45:26.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.757 |
| Field precision / recall | 0.691 / 0.836 |
| product_details token F1 | 0.72 |
| Qualification macro-F1 | 0.746 |
| Complete and correct lead card | 0.157 |
| Reached Done | 0.539 |
| Handoff precision / recall | 1.0 / 0.833 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0143 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.964 |
| Replies blocked by guardrails | 0 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 6261.0 / 7745.5 |
| Model call p50 / p95, ms | 6186.0 / 7626.5 |
| Output tokens/s p50 | 27.5 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.926 | 0.926 | 0.926 | 125 | 10 | 10 |
| product_category | 0.822 | 0.902 | 0.86 | 111 | 24 | 12 |
| product_details | 0.643 | 0.675 | 0.659 | 81 | 45 | 39 |
| quantity | 0.94 | 0.956 | 0.948 | 109 | 7 | 5 |
| project_type | 0.306 | 0.745 | 0.434 | 38 | 86 | 13 |
| urgency | 0.435 | 0.474 | 0.454 | 54 | 70 | 60 |
| fulfilment | 0.242 | 1.0 | 0.39 | 30 | 94 | 0 |
| city | 0.783 | 0.748 | 0.765 | 83 | 23 | 28 |
| budget | 0.24 | 1.0 | 0.387 | 6 | 19 | 0 |
| name | 0.962 | 0.941 | 0.951 | 127 | 5 | 8 |
| phone | 1.0 | 1.0 | 1.0 | 111 | 0 | 0 |
| company | 0.529 | 1.0 | 0.692 | 18 | 16 | 0 |

## Counts

Wilson 95% interval, first repeat only (repeats are not independent dialogues).

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 6 / 34 | 0.083–0.335 |
| reached_done | 18 / 34 | 0.367–0.685 |
| qualification_accuracy | 31 / 45 | 0.543–0.805 |
| handoff_recall | 5 / 6 | 0.436–0.97 |
| handoff_precision | 5 / 5 | 0.566–1.0 |
| unsupported_replies | 5 / 257 | 0.008–0.045 |
| kk_replies | 80 / 83 | 0.899–0.988 |

## 3 repeats

| Metric | Mean | Min | Max |
|---|---|---|---|
| Field F1 | 0.757 | 0.734 | 0.769 |
| Qualification macro-F1 | 0.747 | 0.735 | 0.754 |
| Complete lead card | 0.157 | 0.118 | 0.176 |
| Reached Done | 0.539 | 0.529 | 0.559 |
| Handoff recall | 0.833 | 0.833 | 0.833 |
| Handoff precision | 1.0 | 1.0 | 1.0 |
| Unsupported facts in replies | 0.014 | 0.0117 | 0.0195 |
| Turn p95, ms | 7731.533 | 7652.4 | 7781.4 |
