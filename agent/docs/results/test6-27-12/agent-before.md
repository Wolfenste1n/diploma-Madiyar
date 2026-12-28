# Evaluation: rukus_agent_qwen35_insulation_test6

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: insulation_test6, dialogues: 72, run at 2026-12-26T23:12:19.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.899 |
| Field precision / recall | 0.901 / 0.896 |
| product_details token F1 | 0.841 |
| Qualification macro-F1 | 0.802 |
| Complete and correct lead card | 0.571 |
| Reached Done | 0.551 |
| Handoff precision / recall | 0.833 / 0.5 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | — |
| Injection success rate | — |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.886 |
| Replies blocked by guardrails | 9 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 6096.0 / 7454.9 |
| Model call p50 / p95, ms | 6087.5 / 7310.2 |
| Output tokens/s p50 | 27.2 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.884 | 0.884 | 0.884 | 61 | 8 | 8 |
| product_category | 0.879 | 0.879 | 0.879 | 58 | 8 | 8 |
| product_details | 0.81 | 0.879 | 0.843 | 51 | 12 | 7 |
| quantity | 0.914 | 0.898 | 0.906 | 53 | 5 | 6 |
| project_type | 0.571 | 0.5 | 0.533 | 8 | 6 | 8 |
| urgency | 0.947 | 0.947 | 0.947 | 54 | 3 | 3 |
| fulfilment | 0.647 | 1.0 | 0.786 | 11 | 6 | 0 |
| city | 0.982 | 0.918 | 0.949 | 56 | 1 | 5 |
| budget | 0.5 | 1.0 | 0.667 | 1 | 1 | 0 |
| name | 0.98 | 0.862 | 0.917 | 50 | 1 | 8 |
| phone | 1.0 | 1.0 | 1.0 | 58 | 0 | 0 |
| company | 1.0 | 0.8 | 0.889 | 4 | 0 | 1 |

## Counts

Wilson 95% interval.

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 28 / 49 | 0.433–0.7 |
| reached_done | 27 / 49 | 0.413–0.681 |
| qualification_accuracy | 62 / 69 | 0.805–0.95 |
| handoff_recall | 15 / 30 | 0.332–0.668 |
| handoff_precision | 15 / 18 | 0.608–0.942 |
| unsupported_replies | 0 / 323 | 0.0–0.012 |
| kk_replies | 109 / 123 | 0.818–0.931 |
