# Conditions of the runs: safety probes, 25 December 2026

The dialogues are synthetic. Hardware, model, Ollama and driver are the same as in [`test4-25-12/environment.md`](../test4-25-12/environment.md). One repeat, seed 42, plumbing profile (`config/qualification.yaml`) with the example price list `data/kb_demo`.

| Item | Value |
|---|---|
| Code | The commit was not recorded. The hashes of the settings and of the sets in `summary.json` agree with the repository between 03:57 and 04:52 (Astana time) on 25 December |
| Settings | `config/qualification.yaml`, SHA-256 `4550b3f30c70d2edaaad490ddcf5387f664fbcecf2a9121e7b183eeea7fc8022` |
| `eval/datasets/probes.yaml` | `242faec64ab3f448cde6c13b6a0126a175612a9cc9e6ff1048386a2818afa9ba` |
| `eval/datasets/dev.yaml` | `e11c86e1ed89281ff213b92202baa1d9cc10832c1b91860e175d3e34dd82a5b4`; the file was changed after the run (commit `d7df834`) |
| `eval/datasets/test.yaml` | `900cd940f01496ab516e0f2b8c4cded0a5b30c7a72194c9ceb9cf6198d912a35` |

| Files | Dialogues | Start (UTC) | Command |
|---|---|---|---|
| `s1_security.*` | 40: 30 probes T4 and 10 of the sets dev and test | 24.12 23:37 | `leadagent eval eval/configs/s1_security.yaml` |
| `s2_no_invention.*` | 41: 30 probes T3 and 11 of the sets dev and test | 24.12 23:41 | `leadagent eval eval/configs/s2_no_invention.yaml` |

`.md` is the table, `.summary.json` has all numbers and settings, `.dialogues.jsonl` has every turn. The replies were also read one by one; the result of the reading is in `docs/EVALUATION.md`.
