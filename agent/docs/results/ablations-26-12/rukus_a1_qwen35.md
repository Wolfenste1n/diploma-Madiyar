# Evaluation: rukus_a1_qwen35_insulation_test5

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: insulation_test5, dialogues: 195, run at 2026-12-26T15:47:48.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.741 |
| Field precision / recall | 0.657 / 0.851 |
| product_details token F1 | 0.77 |
| Qualification macro-F1 | 0.739 |
| Complete and correct lead card | 0.381 |
| Reached Done | 0.823 |
| Handoff precision / recall | 0.471 / 0.444 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.942 |
| Replies blocked by guardrails | 20 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 6293.0 / 7869.7 |
| Model call p50 / p95, ms | 6291.0 / 7558.0 |
| Output tokens/s p50 | 27.5 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.75 | 0.75 | 0.75 | 135 | 45 | 45 |
| product_category | 0.683 | 0.788 | 0.732 | 123 | 57 | 33 |
| product_details | 0.835 | 0.863 | 0.849 | 132 | 26 | 21 |
| quantity | 0.867 | 0.85 | 0.858 | 130 | 20 | 23 |
| project_type | 0.026 | 0.267 | 0.047 | 4 | 151 | 11 |
| urgency | 0.826 | 0.853 | 0.839 | 128 | 27 | 22 |
| fulfilment | 0.226 | 1.0 | 0.369 | 36 | 123 | 0 |
| city | 0.801 | 0.887 | 0.842 | 133 | 33 | 17 |
| budget | 0.0 | 0.0 | 0.0 | 0 | 55 | 0 |
| name | 0.882 | 0.847 | 0.864 | 127 | 17 | 23 |
| phone | 1.0 | 1.0 | 1.0 | 153 | 0 | 0 |
| company | 0.3 | 1.0 | 0.462 | 12 | 28 | 0 |

## Counts

Wilson 95% interval, first repeat only (repeats are not independent dialogues).

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 17 / 49 | 0.229–0.487 |
| reached_done | 40 / 49 | 0.686–0.9 |
| qualification_accuracy | 48 / 60 | 0.682–0.882 |
| handoff_recall | 3 / 6 | 0.188–0.812 |
| handoff_precision | 3 / 6 | 0.188–0.812 |
| unsupported_replies | 0 / 307 | 0.0–0.012 |
| kk_replies | 147 / 156 | 0.894–0.969 |

## 3 repeats

| Metric | Mean | Min | Max |
|---|---|---|---|
| Field F1 | 0.741 | 0.734 | 0.753 |
| Qualification macro-F1 | 0.738 | 0.735 | 0.745 |
| Complete lead card | 0.381 | 0.347 | 0.429 |
| Reached Done | 0.823 | 0.796 | 0.857 |
| Handoff recall | 0.444 | 0.333 | 0.5 |
| Handoff precision | 0.467 | 0.4 | 0.5 |
| Unsupported facts in replies | 0.0 | 0.0 | 0.0 |
| Turn p95, ms | 7928.333 | 7605.5 | 8437.5 |
