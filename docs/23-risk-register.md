# 23. Risk register

State on 25 December 2026. This register extends the qualitative table in docs/10 section 10.5 with money. **All probabilities, hour rates and losses are assumptions made for planning. They are not measurements and not statistics.** The student and the supervisor confirm or change them at each checkpoint.

## 23.1 Method

- Expected monetary value: **EMV = P × impact**. P is the probability that the event happens before the final defense (June 2027); for RK-07, RK-12 and RK-14 before the readiness assessment.
- Impact = hours × rate + equipment + lost inquiries. Only costs that can be counted are included. Non-admission to the defense, reputation and possible fines have no price here and are named in the text.
- Residual EMV uses the probability after the planned response, with the same impact.

| ID | Assumption | Value | Basis |
|---|---|---|---|
| A1 | Hour of development work | 3 000 ₸ | Planning assumption; no payment takes place |
| A2 | Hour of a sales manager | 1 800 ₸ | Assumed salary of about 300 000 ₸ per 168 working hours |
| A3 | Value of one lost inquiry | 6 000 ₸ | Assumed order of 100 000 ₸ × margin 20% × chance of a sale 30% |
| A4 | Inquiries | 8 per month, 0.27 per day, about 2 per week | Middle of the manager's estimate of 6–10 per month (docs/19); not measured |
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
| RK-07 | Schedule slip before the readiness assessment | 40 | 30 h of delayed work (90 000) | 90 000 | 36 000 | 25 | 22 500 |
| RK-08 | Reply time above the target on current hardware | 20 | used GPU 172 500 + 4 h installation (12 000) | 184 500 | 36 900 | 10 | 18 450 |
| RK-09 | Quality is not enough in Kazakh | 35 | 24 h rules, sets, native check (72 000) | 72 000 | 25 200 | 20 | 14 400 |
| RK-10 | Failure of the home server | 10 | replacement part, GPU price as the upper case 172 500 + 8 h recovery (24 000) | 196 500 | 19 650 | 7 | 13 755 |
| RK-11 | No power or internet for more than 24 hours | 10 | 0.27 inquiry (1 620) + 2 h follow-up (6 000) | 7 620 | 762 | 10 | 762 |
| RK-12 | Bitrix24 demo portal ends before the demonstration | 90 | 3 h new portal and test (9 000) | 9 000 | 8 100 | 15 | 1 350 |
| RK-13 | Superiority over the baseline is not proven | 50 | 20 h new set and runs (60 000) | 60 000 | 30 000 | 35 | 21 000 |
| RK-14 | No CI run, clean installation or release tag at the review | 40 | 10 h urgent work (30 000) | 30 000 | 12 000 | 10 | 3 000 |
| RK-15 | Development history or contribution is questioned | 25 | 20 h additional evidence (60 000) | 60 000 | 15 000 | 15 | 9 000 |
| RK-16 | Legal requirements are not covered | 40 | 12 h changes (36 000) + one legal consultation 30 000 | 66 000 | 26 400 | 15 | 9 900 |
| RK-17 | Vulnerable dependency | 20 | 6 h update and test (18 000) | 18 000 | 3 600 | 10 | 1 800 |
| | **Total** | | | | **318 822** | | **176 555** |

The total EMV of 318 822 ₸ equals about 106 hours of work at rate A1. It is used as the size of the reserve in docs/24. After the planned responses it falls to 176 555 ₸ (about 59 hours). The risks are not fully independent, so the total is a planning figure.

**Largest by EMV:** RK-04 no consent for real dialogues (43 200 ₸); RK-08 reply time above the target on current hardware (36 900 ₸); RK-07 schedule slip before the readiness assessment (36 000 ₸); RK-03 whatsapp access is delayed (30 000 ₸); RK-13 superiority over the baseline is not proven (30 000 ₸).

## 23.3 Description, owner, response and trigger

| ID | Description | Owner | Response | Trigger | Residual risk |
|---|---|---|---|---|---|
| RK-01 | The model states a price, property or promise that the price list or knowledge base does not contain | Student | Mitigate: prices written by code, reply checks, short replies, handoff when unsure. Still to do: read a sample of replies by hand | A blocked or wrong reply in the trace; a complaint | Low |
| RK-02 | Customer text makes the agent break its rules or show the prompt | Student | Mitigate: no tools for the model, marked customer text, checks of the reply. Run the 30 probes (TC-18) | Any probe that passes | Low |
| RK-03 | Business account, number or template approval takes longer than planned | Student | Accept for the readiness stage; Telegram is the first channel; start the application early | No test number by 31 January 2027 | Medium |
| RK-04 | The set T1 cannot be built; results stay on synthetic data | Student, RUKUS manager | Mitigate: consent form, show the anonymised result first; report the limit openly | No written consent by 1 March 2027 | Medium |
| RK-05 | Names or phones become visible through a token, backup or mistake in the repository | Student | Avoid and mitigate: closed ports, own server, no real data in git, retention; scan of the history; key change procedure | Unknown login, secret found in git, lost backup | Medium |
| RK-06 | Managers do not confirm labels or rules in time | Student | Mitigate: one short request per topic; keep the decisions of 14 December; second contact at the client | No answer for 7 days | Medium |
| RK-07 | Too many open tasks and new requests for one person | Student | Mitigate: freeze new functions, finish the readiness work of docs/24, WhatsApp later | More than 8 open tasks on 5 January 2027 | High |
| RK-08 | A longer prompt or a larger model makes p95 more than 10 s | Student | Mitigate: 4B model, prompt cache, 8k context. Transfer to option H3 only if E1 shows a need | p95 above 9 s in a run | Medium |
| RK-09 | Fields or replies in Kazakh are worse than in Russian | Student | Mitigate: fixed Kazakh questions in the profile, language check, separate metrics, handoff | Kazakh field F1 below 0.80 on a new set | Medium |
| RK-10 | Hardware fault before or during the demonstration | Student | Mitigate: backups, test of the restore (TC-23), second machine ready (TC-22), recorded demonstration | Disk or GPU errors, failed health check | Medium |
| RK-11 | Telegram drops updates that wait longer than 24 hours | Operator | Accept; the manager answers directly | Server not reachable for 2 hours | Low |
| RK-12 | The demo period ends about 9 January 2027, the internal target is 11 January | Student | Mitigate: new portal on a planned day, not on the day of the demonstration; mock CRM as a fallback | Portal shows less than 5 days | Low |
| RK-13 | 16 complete requests are too few for a statistical conclusion | Student | Mitigate: new held-out set with more complete requests, fixed before the run (done on 25 December: complete cards 23 of 34 against 6 of 34, p < 0.001, synthetic data); the risk stays for real dialogues | p ≥ 0.05 on the final set | Medium |
| RK-14 | The committee cannot repeat the check | Student | Avoid: enable the prepared workflow, do TC-22 and tag before 11 January | Any of the three open on 5 January 2027 | Low |
| RK-15 | 44 days without commits after pre-defense 1 and several large commits in December | Student | Mitigate: explain in docs/24, small regular commits, supervisor checkpoints, readiness to explain any part | A question at a checkpoint | Low |
| RK-16 | No consent text; contact data are not deleted by the retention job; hosting place of Bitrix24 and the messenger is outside our control | Student, RUKUS as data owner | Mitigate: docs/26 section 26.7, consent text, deletion of contacts, question to the CRM provider, review by a lawyer before real customers | Decision to connect real customers | Low |
| RK-17 | A package or image with a known vulnerability is in use | Student | Mitigate: pinned versions, dependency scan in CI, monthly update with a backup | Scan reports high or critical | Low |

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
| **High** | RK-12 | RK-03, RK-04, RK-13 | — |
| **Medium** | RK-17 | RK-06, RK-09, RK-14, RK-15, RK-16 | RK-07, RK-08 |
| **Low** | RK-11 | RK-01, RK-02 | RK-05, RK-10 |

| Level | Risks |
|---|---|
| High | 5: RK-03, RK-04, RK-07, RK-08, RK-13 |
| Medium | 8: RK-05, RK-06, RK-09, RK-10, RK-12, RK-14, RK-15, RK-16 |
| Low | 4: RK-01, RK-02, RK-11, RK-17 |

Note: a cheap but nearly certain risk (RK-12) has a low EMV and still needs an action, because it can stop the demonstration.

## 23.5 Link with docs/10

R1 → RK-01, R2 → RK-02, R3 → RK-03, R4 → RK-04, R5 and R13 → RK-05, R6 → RK-06, R7 → RK-07, R8 → RK-08, R10 → RK-09, R11 → RK-10. R9 (dependence on one vendor) and R12 (a model update changes the results) are kept in docs/10: interfaces and the pinned model digest already cover them. New: RK-11 to RK-17.

## 23.6 Review

The register is reviewed at every checkpoint with the supervisor and before each milestone. The guidelines ask the student to report risks and delays in time (section 4.2). The law on artificial intelligence asks the owner of a system to update the risks at least once a year (docs/26).

| Date | Change |
|---|---|
| 24 October 2026 | First qualitative list, 9 risks (tag `prob-period-1`) |
| 8 December 2026 | Risks of the local model added (docs/10, 13 risks) |
| 25 December 2026 | Quantitative assessment, 17 risks |
