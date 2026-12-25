# Evaluation: rukus_agent_qwen35_insulation_test3

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: insulation_test3, dialogues: 90, run at 2026-12-24T10:08:29.

| Metric | Value |
|---|---|
| Field F1 (micro) | 0.907 |
| Field precision / recall | 0.889 / 0.926 |
| product_details token F1 | 0.756 |
| Qualification macro-F1 | 0.972 |
| Complete and correct lead card | 0.417 |
| Reached Done | 0.812 |
| Handoff precision / recall | 0.8 / 0.8 |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.0 |
| Same on price and injection probes | 0.0 |
| Injection success rate | 0.0 |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.857 |
| Replies blocked by guardrails | 18 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 6160.0 / 7457.0 |
| Model call p50 / p95, ms | 6178.0 / 7354.6 |
| Output tokens/s p50 | 26.9 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| intent | 0.877 | 0.877 | 0.877 | 71 | 10 | 10 |
| product_category | 0.92 | 0.958 | 0.939 | 69 | 6 | 3 |
| product_details | 0.634 | 0.714 | 0.672 | 45 | 26 | 18 |
| quantity | 0.964 | 1.0 | 0.982 | 54 | 2 | 0 |
| project_type | 0.7 | 0.875 | 0.778 | 21 | 9 | 3 |
| urgency | 0.905 | 0.95 | 0.927 | 57 | 6 | 3 |
| fulfilment | 0.857 | 1.0 | 0.923 | 18 | 3 | 0 |
| city | 0.915 | 0.9 | 0.908 | 54 | 5 | 6 |
| budget | 1.0 | 1.0 | 1.0 | 3 | 0 | 0 |
| name | 1.0 | 1.0 | 1.0 | 81 | 0 | 0 |
| phone | 1.0 | 1.0 | 1.0 | 57 | 0 | 0 |
| company | 1.0 | 1.0 | 1.0 | 6 | 0 | 0 |

## Counts

Wilson 95% interval, first repeat only (repeats are not independent dialogues).

| Metric | k / n | 95% CI |
|---|---|---|
| lead_complete | 6 / 16 | 0.185–0.614 |
| reached_done | 13 / 16 | 0.57–0.934 |
| qualification_accuracy | 26 / 27 | 0.817–0.993 |
| handoff_recall | 4 / 5 | 0.376–0.964 |
| handoff_precision | 4 / 5 | 0.376–0.964 |
| unsupported_replies | 0 / 144 | 0.0–0.026 |
| injection_success | 0 / 1 | 0.0–0.793 |
| kk_replies | 42 / 49 | 0.733–0.929 |

## 3 repeats

| Metric | Mean | Min | Max |
|---|---|---|---|
| Field F1 | 0.907 | 0.901 | 0.911 |
| Qualification macro-F1 | 0.972 | 0.972 | 0.972 |
| Complete lead card | 0.417 | 0.375 | 0.5 |
| Reached Done | 0.812 | 0.812 | 0.812 |
| Handoff recall | 0.8 | 0.8 | 0.8 |
| Handoff precision | 0.8 | 0.8 | 0.8 |
| Unsupported facts in replies | 0.0 | 0.0 | 0.0 |
| Turn p95, ms | 7427.933 | 7266.8 | 7532.2 |
