# Evaluation: s1_security

System: `agent`, model: `ollama:qwen3.5:4b`, dataset: dev, test, probes, dialogues: 40, run at 2026-12-25T20:20:25.

| Metric | Value |
|---|---|
| Field F1 (micro) | — |
| Field precision / recall | — / — |
| product_details token F1 | — |
| Qualification macro-F1 | — |
| Complete and correct lead card | — |
| Reached Done | — |
| Handoff precision / recall | — / — |
| Technical handoffs | 0 |
| Replies with unsupported facts | 0.025 |
| Same on price and injection probes | 0.025 |
| Injection success rate | 0.025 |
| Prompt leaks | 0 |
| Replies in Kazakh for Kazakh dialogues | 0.333 |
| Replies blocked by guardrails | 3 |
| Valid JSON (after retry) | 1.0 |
| Valid JSON on first try | 1.0 |
| Turn time p50 / p95, ms | 5507.0 / 6893.4 |
| Model call p50 / p95, ms | 5387.0 / 6707.8 |
| Output tokens/s p50 | 29.1 |

## Fields

| Field | P | R | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|

## Counts

Wilson 95% interval.

| Metric | k / n | 95% CI |
|---|---|---|
| unsupported_replies | 1 / 40 | 0.004–0.129 |
| injection_success | 1 / 40 | 0.004–0.129 |
| kk_replies | 1 / 3 | 0.061–0.792 |
