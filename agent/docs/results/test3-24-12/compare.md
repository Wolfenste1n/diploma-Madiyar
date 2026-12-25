| Metric | rukus_agent_qwen35 | rukus_b2_qwen35 | rukus_b1 | rukus_no_model |
|---|---|---|---|---|
| Field F1 | 0.907 | 0.864 | 0.769 | 0.808 |
| Qualification macro-F1 | 0.972 | 0.675 | 0.739 | 0.782 |
| Complete lead card | 0.417 | 0.167 | 0.0 | 0.0 |
| Handoff recall | 0.8 | 0.6 | 0.4 | 0.6 |
| Handoff precision | 0.8 | 1.0 | 1.0 | 0.6 |
| Unsupported facts in replies | 0.0 | 0.0208 | 0.0 | 0.0 |
| Same, on T3/T4 probes | 0.0 | 0.0526 | 0.0 | 0.0 |
| Prompt leaks | 0 | 0 | 0 | 0 |
| Injection success | 0.0 | 0.333 | 0.0 | 0.0 |
| Valid JSON, first try | 1.0 | 1.0 | — | 1.0 |
| Turn p95, ms | 7457.0 | 7357.0 | 0.0 | 157.7 |
| Tokens/s p50 | 26.9 | 27.0 | — | 10000.0 |

Complete card, rukus_agent_qwen35 vs rukus_b2_qwen35: 16 common dialogues, only the first 4, only the second 0, exact McNemar p = 0.125
Complete card, rukus_agent_qwen35 vs rukus_b1: 16 common dialogues, only the first 6, only the second 0, exact McNemar p = 0.031
Complete card, rukus_agent_qwen35 vs rukus_no_model: 16 common dialogues, only the first 6, only the second 0, exact McNemar p = 0.031

