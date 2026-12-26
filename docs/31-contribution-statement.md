# 31. Contribution statement (draft)

State on 26 December 2026. **Draft for the author: it becomes valid only after he has checked, completed and signed it.** Places marked `[MADIYAR: …]` are filled in by the author.

The project is individual. This document shows for every result which task it belongs to, which pull request contains it and how the result can be checked. The dates are in [CHANGELOG.md](../CHANGELOG.md), the plan and the fact in [docs/24](24-plan-and-progress.md).

## 31.1 Results, tasks and evidence

"Open" means that the pull request is not merged into `main` yet.

| Result | Tasks | Pull requests | How it is confirmed |
|---|---|---|---|
| Problem, scope, evidence, requirements | DIP-3, 4, 8, 28, 31 | tag `prob-period-1`, #16, #26, #63 | docs/01, 02, 06, 18, 19, 22; questionnaires of 14 and 16 December (kept by the author, they contain contacts) |
| Literature, comparison of systems and technologies | DIP-5, 6, 7, 50 | tag `prob-period-1`, #2, #69 | docs/03, 04, 05, references with identifiers, `papers/Sources_verification.xlsx` |
| Architecture and decisions | DIP-9, 45, 50 | tag `prob-period-1`, #2, #48, #63, #69 | docs/07, 25; sources of the diagrams in `diagrams/` |
| Dialogue core: 7 states, 22 allowed transitions, checks of the fields, rules for the classes | DIP-14, 26, 31, 42, 47, 49, 60 | #3, #4, #21, #27, #56, #64, #68, #81 | `agent/src/leadagent/core/`, unit tests, docs/27 |
| Database, queue, repeated delivery, retries | DIP-13, 21, 38 | #3, #20, #46 | `db/`, `queue.py`, `worker.py`; TC-02, TC-03, TC-09 |
| Telegram channel, commands, buttons, quick messages | DIP-13, 33, 34, 46, 48 | #20, #32, #34, #60, #65 | `channels/telegram.py`; TC-01, TC-32, TC-36, TC-37 |
| WhatsApp adapter (checked with a fake server only) | DIP-13, 17 | #20 | `channels/whatsapp.py`; TC-24 |
| Bitrix24 adapter, deal card, task, setup of a portal | DIP-15, 25, 29, 43 | #17, #18, #22, #45, #57 | `crm/`, `core/crm_sync.py`; TC-08, TC-09, TC-35; one check on a demo portal |
| Knowledge base and strict price list | DIP-22, 32, 35, 36 | #19, #30, #36, #39 | `retrieval/`, `core/guardrails.py`; TC-12 to TC-15, TC-34 |
| Evaluation bench, baselines, synthetic sets, runs | DIP-16, 18, 23, 39, 45, 56, 57 | #23, #40, #47, #51, #63, #82; #89, #93, #100 open | `agent/eval/`, `agent/docs/EVALUATION.md`, `agent/docs/results/` with hashes |
| Security and personal data | DIP-27, 44 | #58 | docs/21, 26, 28; TC-18 to TC-20, TC-27, TC-33 |
| Deployment, backup, server, CI | DIP-24, 30, 37, 45 | #24, #41, #63, #70 | `agent/docker-compose.yml`, `agent/deploy/`, `.github/workflows/tests.yml`, docs/12; TC-22 (partly) and TC-23 |
| Project management | DIP-1, 2, 12, 45, 50, 51 | #16, #63, #69 | YouTrack project DIP, docs/10, 11, 23, 24 |

Results that do not exist yet and must not be counted: measurements at the client, real dialogues, a WhatsApp number, an installation on a second machine, a release tag after `prob-period-1`.

## 31.2 What is not the author's own work

| Component | Origin | Where it is described |
|---|---|---|
| Language models (`qwen3.5:4b` and the compared ones), embedding model bge-m3 | Their vendors; used without changes, not trained or fine-tuned here | docs/14, section 14.2 |
| Ollama, PostgreSQL, Redis, Qdrant, Docker, Python libraries | Open source projects; used without changes | docs/14, section 14.1 |
| Telegram Bot API, WhatsApp Cloud API, Bitrix24 | External services | docs/14, section 14.3 |
| Methods from publications (state tracking, retrieval, injection attacks, statistical tests) | Authors of the publications | docs/03, docs/references.md |
| Papers in `papers/` | Authors and publishers | papers/README.md |

[MADIYAR: is there any code fragment taken from another source? If yes: file, origin, licence; if no, say so in your own words]

## 31.3 What came from other people

| Source | What it gave |
|---|---|
| First representative of TOO «RUKUS» | Decisions on the classes and the handoff, estimate of the volume, price list |
| Second representative of TOO «RUKUS» | His own answers to the same questions, product groups outside the price list |
| Two experts in October (docs/02) | Description of the problem at companies with many messages |
| Supervisor | Review of 9 November (GitHub issue #1): rules agreed with the client, working scenario, baseline of the client, equal conditions of the comparison. How each comment was handled: docs/11 |

All dialogues of the evaluation are synthetic, and their labels follow the rules of docs/18. No manager of the client has labelled them.

## 31.4 Work before and outside the course

- The state at pre-defense 1 is the tag `prob-period-1`. A part of the code existed before its first commit on 11 December (docs/22, section 22.9). [MADIYAR: when did the work on that prototype begin?]
- Between 25 October and 7 December there are no commits and no closed tasks. [MADIYAR: explanation in your own words]
- [MADIYAR: is a part of this material also submitted in another course? Which part, and who agreed?]

## 31.5 Statement of the author

[MADIYAR: two or three sentences in your own words: what you decided, what you did, what you can explain and show]

| | |
|---|---|
| Name | Madiyar Kenzhebayev, SE-2407 |
| Date | [MADIYAR: date] |
| Signature | [MADIYAR: signature] |
