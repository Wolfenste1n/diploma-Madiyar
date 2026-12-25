# Changelog

One section per tag. Dates are those of git and GitHub in Astana time (UTC+5). A line is a pull request that was merged into `main`; the number in front is the YouTrack task. State on 25 December 2026.

## Unreleased (next tag: `readiness-1`, planned for January 2027)

### In review, not in `main` yet

The pull requests build on each other and are merged in this order, with #60 before #63.

| Pull request | Opened | Content |
|---|---|---|
| [#48](https://github.com/Wolfenste1n/diploma-Madiyar/pull/48) | 24 December | DIP-40: working instructions, test case results and diagrams |
| [#50](https://github.com/Wolfenste1n/diploma-Madiyar/pull/50) | 24 December | DIP-41: the agent asks the customer how to address him |
| [#51](https://github.com/Wolfenste1n/diploma-Madiyar/pull/51) | 24 December | DIP-23: results on the held-out set test3 |
| [#56](https://github.com/Wolfenste1n/diploma-Madiyar/pull/56) | 25 December | DIP-42: answers in the context of the dialogue; missing size and unit are asked; cancelled and changed requests |
| [#57](https://github.com/Wolfenste1n/diploma-Madiyar/pull/57) | 25 December | DIP-43: simple deal card in Bitrix24, command `bitrix-setup`, task for the manager |
| [#58](https://github.com/Wolfenste1n/diploma-Madiyar/pull/58) | 25 December | DIP-44: personal data are erased after a set time, security scans, pinned images |
| [#60](https://github.com/Wolfenste1n/diploma-Madiyar/pull/60) | 25 December | DIP-46: quick messages get one answer, repeated orders, Kazakh texts, accessible test page |
| [#63](https://github.com/Wolfenste1n/diploma-Madiyar/pull/63) | 25 December | DIP-45: documents for the readiness assessment, held-out set test4, corrected one-prompt baseline |
| [#64](https://github.com/Wolfenste1n/diploma-Madiyar/pull/64) | 25 December | DIP-47: the dialogue engine is split into smaller modules |
| [#65](https://github.com/Wolfenste1n/diploma-Madiyar/pull/65) | 25 December | DIP-48: ready answers as buttons in Telegram |

Two more are opened on the evening of 25 December, after the table above, and are merged last:

- DIP-49: corrections after forty difficult synthetic dialogues: wishes, lists of products, Latin letters, Kazakh without its letters, requests to delete data; the training CRM writes its log again
- DIP-50: diagrams and documents follow the code, search protocol, draft of the thesis text

In total on that evening: 37 pull requests, 24 merged, 12 open, 1 closed without a merge.

### Merged into `main`

**25 December 2026**

- #46 DIP-38: requests are not lost and the lead card follows the customer
- #47 DIP-39: fair baselines and stricter evaluation metrics

**24 December 2026**

- #39 DIP-36: misspelt product words, advice and products outside the price list
- #40 DIP-23: three local models compared on the pilot price list
- #41 DIP-37: server update procedure and start order of Ollama
- #45 DIP-23: the agent runs on `qwen3.5:4b`, the CRM card is kept up to date

**21 December 2026**

- #26, #27 DIP-31: decisions of the client's manager in the documents and the rules
- #30 DIP-32: answers strictly by the client's price list
- #32 DIP-33: greetings, off-topic messages and stale chats
- #34 DIP-34: Telegram commands, welcome with the price list
- #36 DIP-35: price of a named position in the first reply

**17 December 2026**

- #23 DIP-18: evaluation harness, baselines and first results
- #24 DIP-30: Docker, client stacks, runbook

**16 December 2026**

- #21 DIP-26: B2B profile for technical insulation suppliers
- #22 DIP-29: customer company in the lead and in Bitrix24

**15 December 2026**

- #18 DIP-25: deal mode for Bitrix24 portals without leads
- #19 DIP-22: knowledge base with embeddings and Qdrant
- #20 DIP-13: Telegram gateway, queue, worker and API

**14 December 2026**

- #16 DIP-12: answer to the first-stage review
- #17 DIP-15: CRM adapter and Bitrix24 integration

**12 December 2026**

- #4 DIP-14: fixes after the live Telegram test

**11 December 2026**

- #3 DIP-20, DIP-21, DIP-14: application skeleton, database schema and dialogue core. The code came from a prototype that existed before this date

**8 December 2026**

- #2 DIP-19: documents rewritten for a local model, product documentation

Pull request #29 was closed without a merge on 21 December and replaced by #30.

## `prob-period-1` (24 October 2026)

Pre-defense 1, no application code.

- Documents 01–11: proposal, evidence, literature, comparisons, requirements, architecture, prototype, evaluation plan, project management
- Three diagrams (context, use case, component) and three mock-ups
- Probation report
