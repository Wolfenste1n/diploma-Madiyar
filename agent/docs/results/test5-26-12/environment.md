# Conditions of the runs: insulation_test5, 26 December 2026

| Item | Value |
|---|---|
| Code | Commit `bd08fc9` (recorded in every `summary.json`), frozen before the run |
| Data set | `eval/datasets/insulation_test5.yaml`, 65 synthetic dialogues, SHA-256 `4d566f6a8c3c323efccb362dd84285a0a2c21b4bf1f1e6996db9fab2ba6949cf`; in the repository since commit `ebe5861` of 25 December 23:33, before the first run (26 December 01:27) |
| How the set was made | docs/09, section 9.10 |
| Profile | `profiles/technical_insulation`, the example profile. The settings of the pilot client (questions about the size, buttons, soft handoff, his price list) are not in it |
| Repeats | Agent and B2 three, B1 and the agent without a model one |
| Model, Ollama, graphics card, driver, Python | As in [test4-25-12](../test4-25-12/environment.md) |

Command: `leadagent eval eval/configs/<system>.yaml --dataset eval/datasets/insulation_test5.yaml`. For every system: the table (`.md`), all numbers (`.summary.json`) and all dialogues (`.dialogues.jsonl`).
