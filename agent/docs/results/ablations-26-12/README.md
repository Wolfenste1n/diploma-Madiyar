# Ablations A1 and A2 on test5, 26 December 2026 (DIP-58)

The same code (`bd08fc9`), profile, model and 65 synthetic dialogues as in [test5-26-12](../test5-26-12/environment.md), three repeats each. The set had already been run once with the complete agent, so these are not first runs; nothing was changed in the code between the runs.

| File | Variant |
|---|---|
| `rukus_a1_qwen35.*` | A1: without the checks of the fields against the words of the customer and without a second attempt after an invalid answer (`use_validation: false`, `llm_retries: 0`) |
| `rukus_a2_qwen35.*` | A2: the JSON schema is not sent to the inference server; the answer is parsed from free text (`use_schema: false`), the checks stay on |

Command: `leadagent eval eval/configs/<variant>.yaml --dataset eval/datasets/insulation_test5.yaml`.
