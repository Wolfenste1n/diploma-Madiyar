# Runs of 12–13 December 2026 (profile technical_insulation)

Time in the files is UTC. The model is qwen2.5:3b, if nothing else is said.

| File | What it is |
|---|---|
| `eval_results_rukus_agent_test.md` | agent before the corrections, test (24 dialogues, without Kazakh): the starting point |
| `eval_results_rukus_agent.md` | agent after the first corrections, dev (50 dialogues) |
| `eval_results_rukus_agent_gemma3.md` | the same with gemma3:4b (num_gpu 99), dev |
| `eval_results_v4_rukus_agent.md` | agent after the corrections, dev (50 dialogues) |
| `eval_results_v4_rukus_agent_test.md` | agent after the corrections, test (30 dialogues, 6 of them in Kazakh): the result |
| `eval_results_v4_rukus_b1_test.md` | B1, scenario bot, test |
| `eval_results_v4_rukus_b2_test.md` | B2, one prompt, test |

The numbers on dev are too high: the profile and the engine were corrected by the errors on dev. Systems are compared on test.
The files `docs/results/rukus_*.md` are the first run of 12 December on insulation_dev (24 dialogues).
