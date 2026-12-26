# 11. Supervisor feedback

The supervisor's feedback on the key deliverables and the decision on how each comment is addressed are recorded in the log below and in YouTrack task DIP-12. Each comment gets a decision and a linked change (commit or pull request), so that the review can be traced to concrete improvements.

## 11.1 Feedback log

### Review of the first-stage materials (GitHub issue #1, 9 November 2026)

The answer to this review was published in the same issue on 14 December 2026 with pull request #16 (DIP-12). The issue is open until the supervisor accepts the changes. State on 25 December 2026:

| Comment | Decision and action | Linked change | Status |
|---|---|---|---|
| Agree HOT, WARM and COLD criteria with the client's manager; add borderline cases (for example, an urgent request without sizes) with the class and the moment of handoff | Accepted. Rules and eleven borderline cases for TOO «RUKUS» in section 18; the urgent case without a size and the specification file are implemented and tested | Section 18, DIP-12, DIP-26, DIP-31, PR #16, #21, #26, #27 | One representative of the client answered on 14 December: four changes against the proposal, applied. The second one answered on 16 December and differs in a part of the cases (18.5); one common answer is still needed |
| Show a working Telegram scenario: missing parameters asked, card sent to a test Bitrix24, no duplicate on repeated delivery, no automatic replies after handoff; separate the first version from the WhatsApp iteration in the documentation | Accepted. Iteration table in section 1.6; script in section 20; rehearsal on 12 December (20.3) with fixes in PR #4 | Sections 1.6, 20, PR #4, DIP-12 | Rehearsed; the live demonstration for the supervisor is still to be held |
| Record the client's baseline: volume of inquiries, median time to first reply, share of inquiries without a CRM record | Accepted. Measurement protocol in section 19 | Section 19, DIP-12, DIP-28 | **Not measured yet.** Estimates of two representatives are recorded (19.5), and they differ; the chats of the last 1–2 months are to be counted |
| Compare the agent, a fixed-scenario bot and a single LLM prompt on the same dialogues; the same model version for both LLM variants; real and synthetic results reported separately | Accepted. Conditions added to section 9.6 | Section 9.6, `agent/docs/EVALUATION.md`, DIP-12, DIP-18, DIP-39, PR #23, #47 | Done on synthetic dialogues (sets test3, test4 and, on 26 December, the held-out test5). There are no real dialogues, so there is no second table |
| Pilot client (change reported to the supervisor in the answer of 14 December) | Changed from Altay Santeh Opt to TOO «RUKUS» (Karaganda, technical insulation and waterproofing, B2B); the agent is adapted through a configuration profile | Sections 1.2, 9.2, 18, DIP-12, DIP-26 | Done |

### Questions prepared for the supervisor in October

These questions stood in the log since October. **No separate answer to them is recorded.** The second column shows what was done in the meantime; it is not an opinion of the supervisor.

| Question | What was done since |
|---|---|
| Telegram, WhatsApp, Bitrix24, Russian first: acceptable scope? | Telegram and Bitrix24 work, Kazakh was added, WhatsApp is the second iteration (section 1.6) |
| Is a third expert discussion or a client agreement required? | Two written questionnaires of the pilot client were added (section 2.2) |
| Anything to add or change in the literature and the systems? | Sources were checked again in December; pages of the systems were opened again and linked (section 4.2) |
| Hosted LLM only, or also an own open model? | A local open-weight model was chosen (sections 5 and 25) |
| Are the metrics and baselines sufficient? | The review of 9 November asks for the comparison of three variants; done |
| Official pre-defense dates; document language? | Open |

New comments are added to the first table with the date on the day they are received. After the answer of 14 December no new comment is recorded.

## 11.2 How feedback is processed

1. The comment is entered in the log and in YouTrack (DIP-12) on the day it is received.
2. A decision is agreed with the supervisor: accept, adjust or decline with a reason.
3. The change is made on a branch, referenced in a pull request, and the commit or pull request link is added to the log.
4. The affected section of this report is updated in the next tagged version.
