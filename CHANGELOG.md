# Changelog

One section per tag. Dates are those of git and GitHub in Astana time (UTC+5). A line is a pull request that was merged into `main`; the number in front is the YouTrack task. State on 27 December 2026.

## Unreleased (next tag: `readiness-1`, planned for January 2027)

### In review, not in `main` yet

In the order of the merge, every branch contains the one before it:

- [#84](https://github.com/Wolfenste1n/diploma-Madiyar/pull/84) DIP-52: the model works during the pause for quick messages, first reply 8.6 s in 95% of the cases
- [#85](https://github.com/Wolfenste1n/diploma-Madiyar/pull/85) DIP-53: limit of messages from one customer, note about failed logins
- [#86](https://github.com/Wolfenste1n/diploma-Madiyar/pull/86) DIP-54: words of time in Latin letters with typing errors
- [#87](https://github.com/Wolfenste1n/diploma-Madiyar/pull/87) DIP-55: newer images of PostgreSQL, Redis and Qdrant
- [#89](https://github.com/Wolfenste1n/diploma-Madiyar/pull/89) DIP-58: ablations A1 and A2
- [#91](https://github.com/Wolfenste1n/diploma-Madiyar/pull/91) DIP-62: tests with real services, clean installation in GitHub Actions
- [#93](https://github.com/Wolfenste1n/diploma-Madiyar/pull/93) DIP-59: settings of the search, E3
- [#97](https://github.com/Wolfenste1n/diploma-Madiyar/pull/97) DIP-61: words that call the manager
- [#98](https://github.com/Wolfenste1n/diploma-Madiyar/pull/98) DIP-63: questions of customers about materials in Russian and Kazakh
- [#99](https://github.com/Wolfenste1n/diploma-Madiyar/pull/99) DIP-66: defects found by the review before the release
- [#101](https://github.com/Wolfenste1n/diploma-Madiyar/pull/101) DIP-65: held-out set test6 and its results
- [#102](https://github.com/Wolfenste1n/diploma-Madiyar/pull/102) DIP-64: one state of numbers and figures

On 27 December: 53 pull requests, 40 merged, 12 open, 1 closed without a merge.

### Merged into `main`

**26 December 2026**

- #83 DIP-51: documents after the merge: plan, risks and numbers of the tests
- #82 DIP-56, DIP-57: held-out set test5 and its results
- #81 DIP-60: requests in the manner of customers in Kazakhstan: Kazakh without its letters, sizes in words, confirmations with an addition

**25 December 2026**

- #46 DIP-38: requests are not lost and the lead card follows the customer
- #47 DIP-39: fair baselines and stricter evaluation metrics
- #48 DIP-40: working instructions, test case results and diagrams
- #50 DIP-41: the agent asks the customer how to address him
- #51 DIP-23: results on the held-out set test3
- #56 DIP-42: answers in the context of the dialogue; missing size and unit are asked; cancelled and changed requests
- #57 DIP-43: simple deal card in Bitrix24, command `bitrix-setup`, task for the manager
- #58 DIP-44: personal data are erased after a set time, security scans, pinned images
- #60 DIP-46: quick messages get one answer, repeated orders, Kazakh texts, accessible test page
- #63 DIP-45: documents for the readiness assessment, held-out set test4, corrected one-prompt baseline
- #64 DIP-47: the dialogue engine is split into smaller modules
- #65 DIP-48: ready answers as buttons in Telegram
- #68 DIP-49: corrections after forty difficult synthetic dialogues: wishes, lists of products, Latin letters, requests to delete data; the training CRM writes its log again
- #69 DIP-50: diagrams and documents follow the code, search protocol, draft of the thesis text
- #70 DIP-24: tests, checks and the build of the image in GitHub Actions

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
