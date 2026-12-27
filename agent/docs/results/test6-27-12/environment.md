# Conditions of the runs: insulation_test6, 27 December 2026

| Item | Value |
|---|---|
| Data set | `eval/datasets/insulation_test6.yaml`, 72 synthetic dialogues, SHA-256 `880b7467471b9893425fd1ee0a828da92b1d503643acfcaef69cd0c312b899b7`; in the repository since commit `a6888e5`, before the first run (docs/09, 9.11) |
| After | Code of commit `a6888e5` (DIP-61, DIP-63 and DIP-66 are in it): `agent-after`, `-r2`, `-r3` |
| Before | Code and profile of commit `fa68aca` (DIP-55): `agent-before`, `-r2`, `-r3` |
| Others | Single prompt B2, scenario B1, agent without a model, code of `a6888e5`, one run each |
| Profile | `profiles/technical_insulation`, the example profile |
| Model, Ollama, graphics card, driver, Python | As in [test4-25-12](../test4-25-12/environment.md) |

One run of every version was planned. After the first pair the result was unclear, therefore two more runs of both versions of the agent were made; nothing was changed between them and all six are here. Every run is a process of its own with a new random session mark in the prompt. This mark moves the answers of a whole run, so one run says little.
