# E3: settings of the search in the knowledge base, 26 and 27 December 2026 (DIP-59)

| File | What it is |
|---|---|
| `retrieval.md`, `retrieval.json` | The search alone, bge-m3 without the language model: 113 questions (`eval/datasets/retrieval_questions.yaml`), written before the first measurement, on the three example knowledge bases |
| `e3_qwen35_none.*` | The agent without the search |
| `e3_qwen35_top3.*` | Three fragments, the working setting |
| `e3_qwen35_top8.*` | Eight fragments |

The runs with the model: `qwen3.5:4b`, sets `dev` (44 dialogues) and `probes` (60 one-message probes), plumbing profile with the demo price list, two repeats. The dialogue code was that of `main` at `2fcb899`; the working branch added only the command `eval-retrieval` and the configurations. These are development sets, not held-out ones: the experiment chooses settings and does not measure the quality of the agent.

Commands: `leadagent eval-retrieval eval/datasets/retrieval_questions.yaml --out <folder>`, `leadagent eval eval/configs/e3_qwen35_<variant>.yaml`.
