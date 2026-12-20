# 11. Supervisor feedback

The supervisor's feedback on the key deliverables and the decision on how each comment is addressed are recorded in the log below and in YouTrack task DIP-12. Each comment gets a decision and a linked change (commit or pull request), so that the review can be traced to concrete improvements.

## 11.1 Feedback log

<!-- widths: 15,24,24,22,15 -->
| Deliverable | Question or topic for review | Supervisor feedback | Decision and action | Linked change |
|---|---|---|---|---|
| Proposal and scope (section 1) | Telegram, WhatsApp, Bitrix24, Russian first: acceptable? | | | DIP-12 |
| Evidence (section 2) | Is a third expert discussion or a client agreement required? | | | DIP-12 |
| Literature and systems (sections 3, 4) | Anything to add or change? | | | DIP-12 |
| Technologies (section 5) | Hosted LLM only, or also fine-tuning or an own open model? | | | DIP-12 |
| Requirements and evaluation (sections 6, 9) | Are the metrics and baselines sufficient? | | | DIP-12 |
| Plan (section 10) | Official pre-defense dates; document language? | | | DIP-12 |

### Review of the first-stage materials (GitHub issue #1, 9 November 2026)

| Comment | Decision and action | Linked change | Status |
|---|---|---|---|
| Agree HOT, WARM and COLD criteria with the client's manager; add borderline cases (for example, an urgent request without sizes) with the class and the moment of handoff | Accepted. Rules and eleven borderline cases for TOO «RUKUS» in section 18; the urgent case without a size and the specification file are implemented and tested; to be confirmed with the RUKUS manager | Section 18, DIP-12, DIP-26, DIP-31 | Agreed with the manager on 14.12 (questionnaire): four changes against the proposal, applied to the profile |
| Show a working Telegram scenario: missing parameters asked, card sent to a test Bitrix24, no duplicate on repeated delivery, no automatic replies after handoff; separate the MVP from the WhatsApp iteration in the documentation | Accepted. Iteration table in section 1.6; script in section 20; rehearsal on 12.12 (20.3) with fixes in PR #4 | Sections 1.6, 20, PR #4, DIP-12 | Rehearsed; live demonstration at the next meeting |
| Record the client's baseline: volume of inquiries, median time to first reply, share of inquiries without a CRM record | Accepted. Measurement protocol in section 19 (two weeks before the agent is switched on) | Section 19, DIP-12, DIP-28 | Manager's estimate recorded (19.5); count by chat history of the last 1–2 months agreed |
| Compare the agent, a fixed-scenario bot and a single LLM prompt on the same dialogues; the same model version for both LLM variants; real and synthetic results reported separately | Accepted. Conditions added to section 9.6 | Section 9.6, DIP-12 | Updated |
| Pilot client | Changed from Altay Santeh Opt to TOO «RUKUS» (Karaganda, technical insulation and waterproofing, B2B); the agent is adapted through a configuration profile | Sections 1.2, 9.2, 18, DIP-12, DIP-26 | Done |

## 11.2 How feedback is processed

1. The comment is entered in the log and in YouTrack (DIP-12) on the day it is received.
2. A decision is agreed with the supervisor: accept, adjust or decline with a reason.
3. The change is made on a branch, referenced in a pull request, and the commit or pull request link is added to the log.
4. The affected section of this report is updated in the next tagged version.
