# Conditions of the runs: insulation_test3, 24 and 25 December 2026

The dialogues are synthetic. Hardware, model, settings, Ollama and driver are the same as in [`test4-25-12/environment.md`](../test4-25-12/environment.md).

| Item | Value |
|---|---|
| Data set | `eval/datasets/insulation_test3.yaml`, 30 dialogues. SHA-256 at the runs of 24 December `030523ae…`; after them one comment line in the header was corrected, the file is now `16db956eebe493bd21e9f05d066e1fd13e1b51f3dbbb4d98033389e7a959416a` |
| Code, 24 December (agent, B1, no model, first B2) | Commit `6a6e46ed` (recorded in every `summary.json`) |
| Code, 25 December (corrected B2) | Commit `8dfb371` with one change of four lines in `core/engine.py`, published in commit `6fdb2c5` |

| Files | System | Repeats | Start (UTC) |
|---|---|---|---|
| `rukus_agent_qwen35.*` | Agent | 3 | 24.12 10:08 |
| `rukus_b1.*`, `rukus_no_model.*` | B1; agent without a model | 1 | 24.12 10:08 |
| `rukus_b2_qwen35.*`, `compare.md` | First run of B2, with the error of the bench, and the comparison made from it | 3 | 24.12 10:50 |
| `rukus_b2_qwen35_corrected.*` | Corrected B2: table, all numbers, all dialogues | 3 | 25.12 04:06 – 04:50 |

For every run the table (`.md`), all numbers (`.summary.json`) and all dialogues (`.dialogues.jsonl`) are kept, so the comparison can be counted again.

Command: `leadagent eval eval/configs/rukus_b2_qwen35.yaml --dataset eval/datasets/insulation_test3.yaml`.
