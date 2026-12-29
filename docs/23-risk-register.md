# 23. Risk register

State on 26 December 2026. This register extends the qualitative table in docs/10 section 10.5 with money. **All probabilities, hour rates and losses are assumptions made for planning. They are not measurements and not statistics.** The student and the supervisor confirm or change them at each checkpoint.

## 23.1 Method

- Expected monetary value: **EMV = P × impact**. P is the probability that the event happens before the final defense (June 2027); for RK-07, RK-12 and RK-14 before the readiness assessment.
- Impact = hours × rate + equipment + lost inquiries. Only costs that can be counted are included. Non-admission to the defense, reputation and possible fines have no price here and are named in the text.
- Residual EMV uses the probability after the planned response, with the same impact.

| ID | Assumption | Value | Basis |
|---|---|---|---|
| A1 | Hour of development work | 3 000 ₸ | Planning assumption; no payment takes place |
| A2 | Hour of a sales manager | 1 800 ₸ | Assumed salary of about 300 000 ₸ per 168 working hours |
| A3 | Value of one lost inquiry | 6 000 ₸ | Assumed order of 100 000 ₸ × margin 20% × chance of a sale 30% |
| A4 | Inquiries | 8 per month, 0.27 per day, about 2 per week | Middle of the first representative's estimate of 6–10 per month (docs/19); the second one estimated 0–2, see below the register; not measured |
| A5 | Replacement GPU | 172 500 ₸ | Middle of 160–185 thousand ₸ for a used RTX 3060 12 GB (docs/05 section 5.4, December 2026) |
| A6 | Legal consultation | 30 000 ₸ | Assumption, no offer was requested |

## 23.2 Register with quantitative assessment

| ID | Risk | P, % | Impact calculation (₸) | Impact, ₸ | EMV, ₸ | Residual P, % | Residual EMV, ₸ |
|---|---|---|---|---|---|---|---|
| RK-01 | Wrong price or fact reaches a customer | 15 | margin of one order 20 000 + 6 h fix (18 000) + 3 h manager (5 400) | 43 400 | 6 510 | 7 | 3 038 |
| RK-02 | Successful prompt injection | 10 | 10 h fix (30 000) + agent off for a week: 2 inquiries (12 000) | 42 000 | 4 200 | 5 | 2 100 |
| RK-03 | WhatsApp access is delayed | 50 | 20 h rework and waiting (60 000) | 60 000 | 30 000 | 30 | 18 000 |
| RK-04 | No consent for real dialogues | 60 | 24 h for more synthetic sets and labelling (72 000) | 72 000 | 43 200 | 35 | 25 200 |
| RK-05 | Leak of personal data | 5 | 30 h incident work (90 000) | 90 000 | 4 500 | 3 | 2 700 |
| RK-06 | Pilot client is not available | 35 | 16 h replacement work (48 000) | 48 000 | 16 800 | 20 | 9 600 |
| RK-07 | Schedule slip before the readiness assessment | 50 | 30 h of delayed work (90 000) | 90 000 | 45 000 | 30 | 27 000 |
| RK-08 | Reply time above the target, also with several customers at once | 50 | used GPU 172 500 + 4 h installation (12 000) | 184 500 | 92 250 | 25 | 46 125 |
| RK-09 | Quality is not enough in Kazakh | 35 | 24 h rules, sets, native check (72 000) | 72 000 | 25 200 | 20 | 14 400 |
| RK-10 | Failure of the only home server | 15 | replacement part, GPU price as the upper case 172 500 + 8 h recovery (24 000) | 196 500 | 29 475 | 10 | 19 650 |
| RK-11 | No power or internet for more than 24 hours | 10 | 0.27 inquiry (1 620) + 2 h follow-up (6 000) | 7 620 | 762 | 10 | 762 |
| RK-12 | Bitrix24 demo portal ends before the demonstration | 90 | 3 h new portal and test (9 000) | 9 000 | 8 100 | 15 | 1 350 |
| RK-13 | Superiority over the baseline is not proven | 30 | 20 h new set and runs (60 000) | 60 000 | 18 000 | 20 | 12 000 |
| RK-14 | No installation on a second machine or release tag at the review | 25 | 10 h urgent work (30 000) | 30 000 | 7 500 | 10 | 3 000 |
| RK-15 | Development history or contribution is questioned | 25 | 20 h additional evidence (60 000) | 60 000 | 15 000 | 15 | 9 000 |
| RK-16 | Legal requirements are not covered | 40 | 12 h changes (36 000) + one legal consultation 30 000 | 66 000 | 26 400 | 15 | 9 900 |
| RK-17 | Vulnerable dependency | 20 | 6 h update and test (18 000) | 18 000 | 3 600 | 10 | 1 800 |
| RK-18 | The client confirms other rules: two representatives gave different answers | 50 | 6 h rules and tests (18 000) + 10 h labels of the sets and repeated runs (30 000) | 48 000 | 24 000 | 25 | 12 000 |
| | **Total** | | | | **400 497** | | **217 625** |

The total EMV of 400 497 ₸ equals about 133 hours of work at rate A1. It is used as the size of the reserve in docs/24. After the planned responses it falls to 217 625 ₸ (about 73 hours). The risks are not fully independent, so the total is a planning figure.

**Largest by EMV:** RK-08 reply time above the target, also with several customers at once (92 250 ₸); RK-07 schedule slip before the readiness assessment (45 000 ₸); RK-04 no consent for real dialogues (43 200 ₸); RK-03 WhatsApp access is delayed (30 000 ₸); RK-10 failure of the only home server (29 475 ₸); RK-16 legal requirements are not covered (26 400 ₸).

**Two estimates of the volume.** A4 uses the first representative's estimate. The second one gave 0–2 inquiries per month (docs/19). With one inquiry per month the lost inquiries almost disappear from the calculation:

| ID | Impact with 8 per month, ₸ | Impact with 1 per month, ₸ | EMV with 8, ₸ | EMV with 1, ₸ |
|---|---|---|---|---|
| RK-02 | 42 000 | 30 000 + 0.25 inquiry (1 500) = 31 500 | 4 200 | 3 150 |
| RK-11 | 7 620 | 6 000 + 0.033 inquiry (200) = 6 200 | 762 | 620 |

The total would be 399 305 ₸, so the largest risks and the total hardly depend on this estimate.

## 23.3 Description, owner, response and trigger

| ID | Description | Owner | Response | Trigger | Residual risk |
|---|---|---|---|---|---|
| RK-01 | The model states a price, property or promise that the price list or knowledge base does not contain | Student | Mitigate: prices written by code, reply checks, short replies, handoff when unsure. Still to do: read a sample of replies by hand | A blocked or wrong reply in the trace; a complaint | Low |
| RK-02 | Customer text makes the agent break its rules or show the prompt | Student | Mitigate: no tools for the model, marked customer text, checks of the reply. Run the 30 probes (TC-18) | Any probe that passes | Low |
| RK-03 | Business account, number or template approval takes longer than planned | Student | Accept for the readiness stage; Telegram is the first channel; start the application early | No test number by 31 January 2027 | Medium |
| RK-04 | The set T1 cannot be built; results stay on synthetic data | Student, RUKUS manager | Mitigate: consent form, show the anonymised result first; report the limit openly | No written consent by 1 March 2027 | Medium |
| RK-05 | Names or phones become visible through a token, backup or mistake in the repository | Student | Avoid and mitigate: closed ports, own server, no real data in git, retention; scan of the history; key change procedure | Unknown login, secret found in git, lost backup | Medium |
| RK-06 | Representatives of the client do not confirm labels or rules in time | Student | Mitigate: one short request per topic; keep the decisions of 14 December until a new one; two contacts at the client | No answer for 7 days | Medium |
| RK-07 | Too many open tasks and new requests for one person: on 26 December 18 of 60 tasks are open. The waiting pull requests are merged, but ten new tasks came on the same day | Student | Mitigate: freeze new functions, one dated task a day, finish the readiness work of docs/24, WhatsApp later | More than 8 open tasks on 5 January 2027 | High |
| RK-08 | One graphics card answers one message at a time. The first reply was measured for one customer at a time (p95 8.6 s, TC-17) before the pause of 2.5 s for quick messages was added; with the pause it was 10.1 s; since 26 December the model works during the pause, p95 8.6 s. The target is reached for one customer. With several customers at once the messages wait in the queue; p95 is 24 s with three and 79 s with ten customers (TC-30, docs/16). The impact is the price of a stronger card, if tuning does not help | Student | Mitigate: 4B model, prompt cache, 8k context, plain answers without the model; a shorter pause; repeat TC-17 after each change. Transfer to option H3 only if the target is still missed. At 0–10 inquiries a month several customers at the same minute are rare | p95 above 9 s in a run for one customer; a queue of more than two chats in the pilot | High |
| RK-09 | Fields or replies in Kazakh are worse than in Russian | Student | Mitigate: fixed Kazakh questions in the profile, language check, separate metrics, handoff | Kazakh field F1 below 0.80 on a new set | Medium |
| RK-10 | One home server holds the bot, the database, the model and the test runs; there is no reserve. A fault of the disk, the graphics card or the power supply stops everything. It is also switched off by hand from time to time | Student | Mitigate: daily copies of the database, test of the restore (TC-23, done), a second machine ready (TC-22, not done yet), a recorded demonstration (not made yet) | Disk or GPU errors, failed health check | Medium |
| RK-11 | Telegram drops updates that wait longer than 24 hours | Operator | Accept; the manager answers directly | Server not reachable for 2 hours | Low |
| RK-12 | The demo period ends about 9 January 2027, the demonstration is on 23 January, so the new portal must run longer than that | Student | Mitigate: new portal on a planned day, not on the day of the demonstration; mock CRM as a fallback | Portal shows less than 5 days | Low |
| RK-13 | On the set test4 (25 December, synthetic) the agent fills more complete cards than one prompt: 23 of 34 against 6 of 34, p < 0.001. Its errors were then used for corrections, so a new set was made: on test5 (26 December) 24 of 49 against 9 of 49, p at most 0.003 in every repeat; on the smaller set test3 the difference was not proven (p = 0.219), and nothing is known for real dialogues | Student | Mitigate: a new held-out set fixed by its hash before the run; real dialogues only with consent | p ≥ 0.05 on the final set | Medium |
| RK-14 | The committee cannot repeat the check. The code and the instructions in `main` are now the working version and CI is green; the installation with the model was repeated only on the same server (without the model it runs on a new machine of GitHub Actions for every pull request), and there is no release tag | Student | Avoid: do TC-22 on a second machine and tag before 23 January | Any of these open on 5 January 2027 | Low |
| RK-15 | 44 days without commits after pre-defense 1 and several large commits in December | Student | Mitigate: explain in docs/24, small regular commits, supervisor checkpoints, readiness to explain any part | A question at a checkpoint | Low |
| RK-16 | The consent text is not approved (docs/29); the hosting place of Bitrix24 and of the messenger is outside our control. Name, phone and lead fields are erased one year after the last message since DIP-44, messages after 90 days | Student, RUKUS as data owner | Mitigate: docs/26 section 26.7, approval of the consent text, question to the CRM provider, review by a lawyer before real customers | Decision to connect real customers | Low |
| RK-17 | A package or image with a known vulnerability is in use | Student | Mitigate: pinned versions, dependency scan in CI, monthly update with a backup | Scan reports high or critical | Low |
| RK-18 | The rules of the client follow the second representative since 25 December (docs/18, section 18.6), without a written confirmation. The labels of the evaluation sets follow the first one. If the client asks for one set of rules everywhere, the labels and the results change | Student, both representatives of RUKUS | Mitigate: one common question to both; rules stay in the configuration, not in the code; no new labels before the answer | A manager calls the class of a request wrong; no common answer by 23 January 2027 | Medium |

Not priced: RK-05 and RK-16 may also lead to liability under the law of the Republic of Kazakhstan; RK-14 and RK-15 are linked with the grounds for non-admission in section 4.1 of the guidelines.

## 23.4 Qualitative scale

| Scale | Probability | Impact |
|---|---|---|
| Low | below 20% | below 30 000 ₸ |
| Medium | 20–49% | 30 000–89 999 ₸ |
| High | 50% and more | 90 000 ₸ and more |

Level = probability score × impact score (1–3): 1–2 Low, 3–4 Medium, 6–9 High.

| Probability \ Impact | Low | Medium | High |
|---|---|---|---|
| **High** | RK-12 | RK-03, RK-04, RK-18 | RK-07, RK-08 |
| **Medium** | RK-17 | RK-06, RK-09, RK-13, RK-14, RK-15, RK-16 | — |
| **Low** | RK-11 | RK-01, RK-02 | RK-05, RK-10 |

| Level | Risks |
|---|---|
| High | 5: RK-03, RK-04, RK-07, RK-08, RK-18 |
| Medium | 9: RK-05, RK-06, RK-09, RK-10, RK-12, RK-13, RK-14, RK-15, RK-16 |
| Low | 4: RK-01, RK-02, RK-11, RK-17 |

Note: a cheap but nearly certain risk (RK-12) has a low EMV and still needs an action, because it can stop the demonstration.

## 23.5 Link with docs/10

R1 → RK-01, R2 → RK-02, R3 → RK-03, R4 → RK-04, R5 and R13 → RK-05, R6 → RK-06, R7 → RK-07, R8 → RK-08, R10 → RK-09, R11 → RK-10. R9 (dependence on one vendor) and R12 (a model update changes the results) are kept in docs/10: interfaces and the pinned model digest already cover them. New: RK-11 to RK-18.

## 23.6 Review

The register is reviewed at every checkpoint with the supervisor and before each milestone. The guidelines ask the student to report risks and delays in time (section 4.2). The law on artificial intelligence asks the owner of a system to update the risks at least once a year (docs/26).

| Date | Change |
|---|---|
| 24 October 2026 | First qualitative list, 9 risks (tag `prob-period-1`) |
| 8 December 2026 | Risks of the local model added (docs/10, 13 risks) |
| 25 December 2026 | Quantitative assessment, 17 risks |
| 25 December 2026, second review | RK-08 raised from 20% to 50%: the pause for quick messages and several customers at once. RK-10 from 10% to 15%: one server for everything, no reserve tested. RK-07 from 40% to 50%: 50 tasks, twelve open pull requests. RK-13 lowered from 50% to 30% after the set test4. New RK-18: two different answers of the client. Residual values of RK-07, RK-08, RK-10 and RK-13 changed too. The total rose from 318 822 to 404 997 ₸ |
| 26 December 2026 | RK-14 lowered from 40% to 25%: all pull requests of 24 and 25 December are merged and CI is green; the second machine and the tag are still open. RK-07 stays at 50%: ten new tasks. The total fell from 404 997 to 400 497 ₸ |
