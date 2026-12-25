# Evaluation: rukus_agent_qwen35_insulation_test4

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: insulation_test4, dialogues: 135, run at 2026-12-25T00:02:17.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.934 |
| Field precision / recall | 0.939 / 0.929 |
| product_details token F1 | 0.828 |
| Qualification macro-F1 | 0.881 |
| Complete and correct lead card | 0.657 |
| Reached Done | 0.765 |
| Handoff precision / recall | 1.0 / 1.0 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.964 |
| Replies blocked by guardrails | 22 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 6299.0 / 7636.0 |
| Model call p50 / p95, ms | 6286.0 / 7533.5 |
| Output tokens/s p50 | 26.7 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.926 | 0.926 | 0.926 | 125 | 10 | 10 |
| product_category | 0.976 | 1.0 | 0.988 | 123 | 3 | 0 |
| product_details | 0.917 | 0.925 | 0.921 | 111 | 10 | 9 |
| quantity | 0.923 | 0.947 | 0.935 | 108 | 9 | 6 |
| project_type | 0.688 | 0.647 | 0.667 | 33 | 15 | 18 |
| urgency | 0.973 | 0.947 | 0.96 | 108 | 3 | 6 |
| fulfilment | 1.0 | 0.9 | 0.947 | 27 | 0 | 3 |
| city | 0.87 | 0.847 | 0.858 | 94 | 14 | 17 |
| budget | 0.0 | 0.0 | 0.0 | 0 | 0 | 6 |
| name | 0.993 | 0.993 | 0.993 | 134 | 1 | 1 |
| phone | 1.0 | 1.0 | 1.0 | 111 | 0 | 0 |
| company | 1.0 | 1.0 | 1.0 | 18 | 0 | 0 |

## Counts

Wilson 95% interval, first repeat only (repeats are not independent dialogues).

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 23 / 34 | 0.508–0.809 |
| reached_done | 26 / 34 | 0.6–0.876 |
| qualification_accuracy | 41 / 45 | 0.793–0.965 |
| handoff_recall | 6 / 6 | 0.61–1.0 |
| handoff_precision | 6 / 6 | 0.61–1.0 |
| unsupported_replies | 0 / 257 | 0.0–0.015 |
| kk_replies | 80 / 83 | 0.899–0.988 |

## 3 repeats

| Metric | Mean | Min | Max |
|---|---|---|---|
| Field F1 | 0.934 | 0.928 | 0.938 |
| Qualification macro-F1 | 0.882 | 0.853 | 0.896 |
| Complete lead card | 0.657 | 0.647 | 0.676 |
| Reached Done | 0.765 | 0.765 | 0.765 |
| Handoff recall | 1.0 | 1.0 | 1.0 |
| Handoff precision | 1.0 | 1.0 | 1.0 |
| Unsupported facts in replies | 0.0 | 0.0 | 0.0 |
| Turn p95, ms | 7672.2 | 7553.8 | 7871.8 |
