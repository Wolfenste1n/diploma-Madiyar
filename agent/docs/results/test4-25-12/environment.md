# Conditions of the runs: insulation_test4, 25 December 2026

The dialogues are synthetic: customers, names and phone numbers are invented. Prices come from the example profile in this repository, not from a client.

## Software and hardware

| Item | Value |
|---|---|
| Code | Commit `8dfb371`, a frozen copy. `summary.json` has `commit: null`, because git was not available in the container and `LEADAGENT_COMMIT` was not set; the copy was compared with the commit later: `src`, `profiles` and `eval` are equal, except for the data set itself, which was added to the repository after the run |
| Code of the corrected B2 | The same copy with one change of four lines in `core/engine.py` (published in commit `6fdb2c5`): B2 and A1 keep the values of the model as they are |
| Data set | `eval/datasets/insulation_test4.yaml`, 45 dialogues, SHA-256 `1a823769c0520b93bc9be15709345ea4f08ff48aec4f3573947827ea2921fec3`, written down before the run |
| Profile | `profiles/technical_insulation/qualification.yaml`, SHA-256 `12270ac707653634aca6822269261ccf4d845287f352d50b265c55765f72eb81` |
| Model | `qwen3.5:4b`, Q4_K_M, digest `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04` |
| Embeddings | `bge-m3` on the CPU, digest `790764642607` |
| Model settings | context 8192, at most 512 output tokens, temperature 0.2, no reasoning mode, all layers on the GPU, time limit 60 s, prompt `p7` |
| Search | top 3 fragments, minimum score 0.35 |
| Ollama | 0.40.25 |
| Graphics card | NVIDIA GeForce GTX 1650 SUPER, 4096 MiB, driver 620.73.04 |
| Processor, memory | Ryzen 5 2600, 16 GB |
| System | Ubuntu 26.04, Linux 7.0.0-48-generic; Python 3.12.16 in the image `leadagent-dev` |

The versions of Ollama and of the driver were read on the server on 25 December after the runs; `docs/12` has the same versions for 21 December.

## Runs

Time in UTC (Astana is UTC+5).

| Files | System | Repeats | Start | End |
|---|---|---|---|---|
| `rukus_agent_qwen35.*` | Agent | 3, seeds from 42 | 25.12 00:02 | 01:19 |
| `rukus_b1.*` | B1, fixed scenario | 1, no model | 00:01 | 00:01 |
| `rukus_no_model.*` | Agent with a model that extracts nothing | 1 | 00:01 | 00:02 |
| `rukus_b2_qwen35.*` | B2, one prompt, corrected | 3, seeds from 42 | 02:45 | 04:06 |

The first run of B2 (before the correction of the bench) is not stored here; its numbers are in `docs/EVALUATION.md`.

For every run: `.md` is the table, `.summary.json` has all numbers, settings and hashes, `.dialogues.jsonl` has every turn (customer, reply, fields, flags, time) and the gold labels.

## Command

From the folder `agent` of the commit, with the data set file added:

```bash
leadagent eval eval/configs/rukus_agent_qwen35.yaml --dataset eval/datasets/insulation_test4.yaml
```

The other systems: `rukus_b2_qwen35.yaml`, `rukus_b1.yaml`, `rukus_no_model.yaml`. If Ollama runs on the host and the bench in a container, set `base_url` to `http://host.docker.internal:11434`.

## What to expect from a repeat

The answers of the model are not fully deterministic even with the same seed, so the numbers can differ within the range of the three repeats. Time depends on the graphics card and on other load. The set has since been used for corrections, so a run of a later version on it is not a held-out result. The complete list of installed packages of that day was not saved; the direct dependencies are pinned in `requirements.txt` of the commit.
