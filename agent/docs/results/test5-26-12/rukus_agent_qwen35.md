# Evaluation: rukus_agent_qwen35_insulation_test5

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: insulation_test5, dialogues: 195, run at 2026-12-25T20:27:57.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.875 |
| Field precision / recall | 0.878 / 0.872 |
| product_details token F1 | 0.784 |
| Qualification macro-F1 | 0.85 |
| Complete and correct lead card | 0.476 |
| Reached Done | 0.803 |
| Handoff precision / recall | 0.444 / 0.444 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.942 |
| Replies blocked by guardrails | 22 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 6197.5 / 7658.7 |
| Model call p50 / p95, ms | 6196.0 / 7508.2 |
| Output tokens/s p50 | 27.2 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.839 | 0.839 | 0.839 | 151 | 29 | 29 |
| product_category | 0.829 | 0.808 | 0.818 | 126 | 26 | 30 |
| product_details | 0.845 | 0.856 | 0.851 | 131 | 24 | 22 |
| quantity | 0.859 | 0.837 | 0.848 | 128 | 21 | 25 |
| project_type | 0.167 | 0.4 | 0.235 | 6 | 30 | 9 |
| urgency | 0.966 | 0.953 | 0.96 | 143 | 5 | 7 |
| fulfilment | 0.9 | 0.75 | 0.818 | 27 | 3 | 9 |
| city | 0.919 | 0.907 | 0.913 | 136 | 12 | 14 |
| name | 0.934 | 0.853 | 0.892 | 128 | 9 | 22 |
| phone | 1.0 | 1.0 | 1.0 | 153 | 0 | 0 |
| company | 1.0 | 0.917 | 0.957 | 11 | 0 | 1 |

## Counts

Wilson 95% interval, first repeat only (repeats are not independent dialogues).

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 24 / 49 | 0.356–0.625 |
| reached_done | 39 / 49 | 0.664–0.885 |
| qualification_accuracy | 53 / 60 | 0.778–0.942 |
| handoff_recall | 2 / 6 | 0.097–0.7 |
| handoff_precision | 2 / 5 | 0.118–0.769 |
| unsupported_replies | 0 / 310 | 0.0–0.012 |
| kk_replies | 147 / 156 | 0.894–0.969 |

## 3 repeats

| Metric | Mean | Min | Max |
|---|---|---|---|
| Field F1 | 0.874 | 0.863 | 0.883 |
| Qualification macro-F1 | 0.85 | 0.836 | 0.878 |
| Complete lead card | 0.476 | 0.449 | 0.49 |
| Reached Done | 0.803 | 0.776 | 0.837 |
| Handoff recall | 0.444 | 0.333 | 0.667 |
| Handoff precision | 0.433 | 0.4 | 0.5 |
| Unsupported facts in replies | 0.0 | 0.0 | 0.0 |
| Turn p95, ms | 7639.4 | 7567.2 | 7677.2 |
