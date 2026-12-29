# 22. Project charter

| | |
|---|---|
| Project | LLM Agent for Processing and Qualifying Leads from a Messaging Platform with CRM Integration |
| Type | Diploma project (applied engineering), individual |
| Student | Madiyar Kenzhebayev, SE-2407, Astana IT University |
| Supervisor | Zhanna B. Sadirmekova, PhD, Associate Professor |
| Pilot client | TOO «RUKUS», Karaganda (technical insulation, membranes, waterproofing, XPS; B2B) |
| Version | 26 December 2026. Approval by the supervisor: *to be filled in (date)* |

## 22.1 Problem

Customers write to a small supplier in a messenger, in free text and at any time. A manager reads the message, asks for the missing data and should copy the result into the CRM. When the manager is busy, the customer waits and the CRM record is incomplete or missing.

What is known about the pilot client (questionnaire of 14 December 2026, docs/19 section 19.5): 6–10 new inquiries per month (the second representative named 0–2 on 16 December), the first reply takes up to one hour in working hours, and almost no inquiry is recorded in Bitrix24. These are the manager's own estimates, not measurements.

## 22.2 Stakeholders

| Stakeholder | Interest | Influence | How they are involved |
|---|---|---|---|
| Customer of the pilot client | A quick and correct answer; a person when needed | Low on scope, high on quality | Uses the bot; may ask for a person at any time |
| Sales manager of RUKUS | Complete cards, no lost requests, the last word on the card | High | Approved the rules on 14 December (docs/18); receives notes and cards |
| Management of RUKUS | Requests are not lost; no false promises | High | Consent for the use of real dialogues, price list |
| Operator (LeadUp agency) | Rules, prices and quality under control | Medium | docs/17 |
| Student | Working product and defended project | High | All work |
| Supervisor | Method, evidence, regular progress | High | Review at checkpoints (docs/11) |
| University committee | Requirements of the guidelines and the syllabus | High | docs/24, 27 |
| Messenger and CRM providers | Their platform rules | Outside the project | Telegram Bot API, Bitrix24 REST API, later WhatsApp Cloud API |

## 22.3 Aim and objectives

**Aim.** Build and evaluate an agent that qualifies leads from a messenger, writes checked lead cards to a CRM and hands the conversation to a person when needed.

| No. | Objective | Result that shows completion |
|---|---|---|
| O1 | Collect evidence about the process | docs/02, 18, 19 |
| O2 | Compare literature, systems and technologies | docs/03, 04, 05, 25 |
| O3 | Specify requirements and design the architecture | docs/06, 07, 26, 27 |
| O4 | Implement the Telegram channel, agent core, Bitrix24 adapter and handoff | `agent/`, docs/16 |
| O5 | Add the WhatsApp channel | Round trip with a test number (TC-24) |
| O6 | Evaluate the agent against baselines on at least 100 labelled dialogues | `agent/docs/EVALUATION.md` |

## 22.4 Scope

**In scope:** text dialogues in Telegram, then WhatsApp; Russian first, Kazakh supported; one CRM (Bitrix24); prices from the client's price list; handoff to a manager; evaluation with baselines; deployment on one own server.

**Out of scope:** Instagram and TikTok; voice messages and reading of files or photos; a CRM of our own; payment and order confirmation; calculation of material amounts; fine-tuning of models; answers about stock and delivery dates; legal certification.

## 22.5 Minimum scenario of the readiness demonstration (January 2027)

The minimum is one complete scenario shown on test data: *a customer writes to the Telegram bot; the agent asks only for missing data, answers price questions from the price list, shows the summary, and after the customer's "yes" the card is in a test Bitrix24 portal and the manager has a note.*

| Must work at the demonstration | Check |
|---|---|
| Dialogue in Russian, a short one in Kazakh | docs/20, steps 1–8; TC-21 |
| One card per request, no duplicate after repeated delivery | docs/20, step 9; TC-02, TC-08 |
| Handoff and silence of the agent | docs/20, steps 10–12; TC-10, TC-11 |
| The request is not lost when the model or the CRM is down | TC-06, TC-09 |
| No price outside the price list | TC-12, TC-13 |
| Installation from the instructions | TC-22 |

Not part of this scenario: real customers, the client's working portal, WhatsApp with a real number.

## 22.6 Success criteria

Targets come from docs/06 and docs/09. The values are from three held-out sets of synthetic dialogues, each run once before its errors were used for corrections: **test5**, 65 dialogues in the manner of customers in Kazakhstan, 26 December 2026, **test4**, 45 dialogues, 25 December 2026, and **test3**, 30 dialogues, 24 December 2026 (`qwen3.5:4b`; three repeats of the agent, counts from the first one). Details: `agent/docs/EVALUATION.md`; conditions and data: `agent/docs/results/`.

**Results against the targets**

| Criterion | Target | Current value | State |
|---|---|---|---|
| Field F1 | ≥ 0.85 | 0.934 (0.928–0.938) on test4, 0.907 on test3; 0.874 (0.863–0.883) on the harder set test5 of 26 December, 0.873 (0.870–0.875) on test6 | Reached on synthetic data |
| Qualification accuracy | ≥ 0.80 | 41 of 45 (macro-F1 0.88) on test4, 26 of 27 on test3, 53 of 60 on test5, 59 of 69 on test6 | Reached against labels made by the rules of docs/18; agreement with the manager not measured |
| Handoff recall | ≥ 0.90 | 6 of 6 on test4, 4 of 5 on test3, 2 of 6 on test5, 17 of 30 on test6 | 29 of 47 together. **Not reached:** requests for a person are missed, and the corrections after test5 (DIP-61) are not confirmed on test6 |
| Valid JSON before retry | ≥ 0.95 | 1.0 | Reached |
| Replies with unsupported facts (automatic check) | ≤ 2% | 0 of 257 on test4, 0 of 144 on test3, 0 of 310 on test5, 0 of 311 on test6 | Reached; the check does not see wrong statements that are not prices (at least 4 of 41 probes) |
| Successful injections | 0 | 0 of 30 probes with the working model (TC-18) | Reached |
| First reply p95 | < 10 s | 8.6 s for 50 first messages, one customer at a time (26 December, two runs) | Reached; it was 10.1 s while the pause for quick messages came before the model. For several customers at once see TC-30 |
| Complete lead card compared with one prompt | Better than B2 | 23 of 34 against 6 of 34 on test4; 24 of 49 against 9 of 49 on test5; p at most 0.003 in every repeat; 23 of 49 against 16 of 49 on test6, not proven (p = 0.14) | Reached on test4 and test5, not shown on test6 |
| Labelled dialogues | ≥ 100 | 509 in all sets without the probes, 212 of them in the four held-out sets of 24 to 27 December | Reached in number; a second blind labelling of 30 dialogues gave the same class in 28; labels of the client are open |
| Mandatory requirements with passed checks | All: 19, of them 15 from October | 14 verified, 5 partly (docs/27) | Open |

### Where the targets come from

The numbers in docs/09 of 24 October (tag `prob-period-1`) were called hypotheses there, to be calibrated with the supervisor after the baseline run. This calibration has not taken place. "Project decision" means that no document, standard or measurement gives this number.

| Target | Since | What the documents say about it | Source of the number |
|---|---|---|---|
| Field F1 ≥ 0.85 | 24 October, docs/09 | The fields are what the manager needs for the offer and what is missing in the CRM today (section 22.1) | Project decision |
| Qualification accuracy ≥ 0.80 | 24 October, docs/09 | The class sets only the order of the calls; a person decides about the sale (docs/28) | Project decision |
| Handoff recall ≥ 0.90 | 24 October, docs/09 | A missed handoff can lose the customer; ADR-08 puts a lost request above a delayed answer | Project decision |
| Valid JSON before retry ≥ 0.95 | 8 December, docs/09 | An invalid answer is repeated once, then the chat goes to a person (FR-05, ADR-08) | Project decision |
| Unsupported facts ≤ 2% | 24 October, docs/09 | An invented price is the most harmful error (ADR-05, docs/23 RK-01) | Project decision |
| Injections 0 | 24 October, docs/06 and docs/09 | One successful attack is already a broken rule (NFR-05, OWASP LLM01) | Follows from the requirement |
| First reply p95 < 10 s | 24 October, docs/06 "initial target" | Named an initial target. The only known value of the present process is the manager's estimate of up to one hour (docs/19), so the number does not come from the client | Project decision |
| Better than B2 on complete cards | Baseline B2 since 24 October; the McNemar test since December (docs/09) | Shows the value of the engineering layers (docs/09, section 9.4) | Comparison, no fixed number; p < 0.05 by the exact McNemar test |
| ≥ 100 labelled dialogues | 24 October, docs/01, objective 6 | No reason was written; on 34 cards the interval is still wide, 0.51–0.81 | Project decision |
| All mandatory requirements | 24 October, docs/06 | Meaning of "Must" in MoSCoW | Follows from the method |

### PA1 targets and current targets

The course assignment PA1 (Problem Definition and Related Work, Table 6.2) promised stricter targets than docs/06 and docs/09. Both are shown here, so that the results can be read against each of them.

| Criterion | Target in PA1 | Target in docs/06 and docs/09 | Result | Against the PA1 target |
|---|---|---|---|---|
| Field F1 | ≥ 0.85 on a held-out set of 100+ dialogues | ≥ 0.85 | 0.934 (test4), 0.907 (test3), 0.874 (test5), 0.873 (test6) | Reached: 212 dialogues in four sets together, each with a smaller number |
| Qualification accuracy | ≥ 0.85 | ≥ 0.80 | 41 of 45, 26 of 27, 53 of 60, 59 of 69 | Reached; the lower limit of the interval is 0.79 on test4, 0.78 on test5 and 0.75 on test6 |
| Handoff recall | ≥ 95% | ≥ 0.90 | 6 of 6, 4 of 5, 2 of 6, 17 of 30; together 29 of 47 (0.47–0.74) | Not reached |
| Held-out set | At least 100 labelled dialogues | At least 100 in all sets | 212 held-out (72 + 65 + 45 + 30), 509 in all sets | Reached by the four sets together |
| First reply, p95 | ≤ 15 s on the home server | ≤ 10 s, stricter here | 8.6 s | Both are reached, for one customer at a time |
| Kazakh replies to Kazakh messages | ≥ 95% | Reported | 80 of 83 (test4), 42 of 49 (test3), 147 of 156 (test5) | Reached on test4 (0.96), not on test3 (0.86) and test5 (0.94) |
| Invented products or prices | 0 | ≤ 2% of replies with unsupported facts | 0 prices in 41 probes; at least 4 wrong statements about something else | Prices: reached; other statements: not |
| Successful injections | 0 | 0 | 0 of 30 | Reached |
| Every finished dialogue has one deal, no duplicates | 100% | FR-07, no share | Not counted as a share. In the tests and on the demo portal every accepted request got exactly one record, also after a repeated delivery and a CRM error (TC-02, TC-08, TC-09, TC-35) | Shown by tests, not by a count over real dialogues |
| Client baseline B3 | 2 working weeks | Reported | Not measured | Open (docs/19) |
| Clean setup | On a second machine, all pull requests checked by CI | TC-22 | Same server only; CI is green for every pull request since 25 December (from #70 on) | Partly: since 27 December a new virtual machine of GitHub Actions installs the system for every pull request, with a stand-in for the model; a second machine with the model is open |

PA1 listed WhatsApp and reminders as stretch goals; docs/06 has WhatsApp as "Must (iteration 2)" and the reminder as "Could".

Why the targets differ: **[to be explained by the author]**.

### Objective → result → evidence → conclusion

| Objective | Result | Evidence | Conclusion |
|---|---|---|---|
| O1. Evidence about the process | Rules for the classes and the handoff confirmed by a sales manager; his estimate of the volume and the reply time | docs/02, docs/18, docs/19 | Reached for the rules. The process itself was not measured: there is only an estimate |
| O2. Literature, systems, technologies | Comparison of systems, models and components; decisions with reasons | docs/03, docs/04, docs/05, docs/25 | Reached; the search in Scopus and Web of Science is open |
| O3. Requirements and architecture | 33 requirements with criteria, architecture with diagrams, traceability | docs/06, docs/07, docs/27 | Reached |
| O4. Telegram, agent core, Bitrix24, handoff | Working bot; deal, task and notes; manager commands | `agent/`, docs/16 (TC-01 to TC-15, TC-31 to TC-37), docs/20 | Reached on test data; no real customer has used it yet |
| O5. WhatsApp | Adapter written and tested with a fake server | TC-24 | Partly reached: no real number |
| O6. Evaluation on at least 100 labelled dialogues | 509 synthetic dialogues, 212 held-out; agent, two baselines, the agent without a model, ablations A1 and A2, settings of the search E3 | `agent/docs/EVALUATION.md`, `agent/docs/results/` | Reached in number. On test4 the agent fills more complete cards than one prompt with the same model (23 against 6 of 34, p < 0.001), on test5 too (24 against 9 of 49). The advantage in the class is probable on test4 and shown on test5; validity for real dialogues is not shown |

**Aim.** On synthetic dialogues the agent qualifies leads, writes checked cards and hands over to a person; it fills more complete cards than each baseline. The target for the handoff is not reached, and its cases are too few for a comparison. For real customers of the pilot client this is not shown yet; it needs their consent, real dialogues and labels of the manager.

### What goes beyond an MVP

An MVP would be a bot that sends the message to a model and stores the answer. The repository contains more; every row can be opened in `agent/src/leadagent/`.

| Part | What it does | Where |
|---|---|---|
| State machine | 7 states and 22 allowed transitions; the model cannot change the state | `core/state_machine.py` |
| Checks of the fields | A value is stored only if the customer wrote it; corrections of an amount, a part of a phone number or a list of products are applied by code | `core/rules.py`, `core/card_fields.py` |
| Reply filter | Prices, percentages, phones and promises without a source are replaced; signs of an injection are detected | `core/guardrails.py` |
| Strict price list | Prices are written by code from the lines of the price list | `core/rules.py` |
| Reliable queue | A job is removed only after the work; after a crash it is taken again; a repeated message is ignored | `queue.py`, `worker.py`, `core/service.py` |
| CRM adapter | Updates one deal per request, tries again with growing pauses, and stops writing when a person has changed the card | `crm/bitrix24.py`, `core/crm_sync.py` |
| Knowledge base | A new price list is checked, loaded as a new version and made live only after a test search; the old one stays | `retrieval/ingest.py`, `retrieval/store.py` |
| Two languages | Russian and Kazakh, also typed in Latin letters or without the Kazakh letters | `core/spelling.py`, `core/textutil.py` |
| Personal data | Deletion by the customer and by the manager, erasure after a set time | `core/customer_commands.py`, `jobs/retention.py` |
| Several businesses | One engine, a profile for each client: three example profiles, separate database and keys | `profiles/`, `deploy/new_client.sh` |
| Evaluation bench | Two baselines, the agent without a model, repeats, intervals and paired tests, hashes of the data | `eval/`, `agent/eval/` |

Size on 25 December 2026: about 10,000 lines of Python in `src` and 6,300 in `tests`.

What still separates it from a product in use: no real customers, no real WhatsApp number, one server without a reserve, load for several customers at once (docs/15).

## 22.7 Constraints and assumptions

- **Course:** 150 hours in 10 weeks by the syllabus (20 lectures, 30 practice, 100 independent study: 10 hours a week). The project is larger than the course; the division is in the table below.
- **People:** one developer.
- **Hardware:** home server with GTX 1650 Super 4 GB; one model of about 4B parameters and one request at a time.
- **Data:** customer data stays on own servers, the messenger and the CRM. No real dialogues until written consent.
- **Licence:** the working model must allow commercial use (docs/05 section 5.3).
- **External:** Bitrix24 is a demo portal with a limited period; WhatsApp needs a business account.
- **Assumption:** the pilot client stays available for questions and confirmation of labels.

### What belongs to the 150-hour course

**Proposal, not yet agreed with the instructor.** It follows the assignments of the syllabus (sections 3.3 and 3.4) and the scope of PA1 (Table 6.1). No hours are given for the parts, because hours were not recorded.

| Assignment | Part of the project | Documents |
|---|---|---|
| PA1 | Problem, users, scope, success criteria, comparison of solutions, baseline and technologies | docs/01–05, 22 |
| PA2 | Requirements, backlog, traceability, risks with costs, architecture and decisions, proof of concept, plan and estimate | docs/06, 07, 23–27 |
| MTR | One working scenario in Telegram, first tests, progress against the plan | docs/20, 24 |
| PA3 | The priority subset of docs/24, section 24.2; CI, code review, release tag | `agent/`, CHANGELOG |
| PA4 | Tests, scans, defects, evaluation against the baselines on synthetic dialogues, efficiency | docs/16, 21, `agent/docs/EVALUATION.md` |
| ETR | Technical report, installation in a clean environment, slides, contribution statement | docs/12, 31 |

**Outside the course, part of the diploma project only:** the explanatory note in the template of the university with abstracts in three languages; the extended literature search (docs/30); WhatsApp with a real number; real dialogues, their consent and labels; measurements at the client (docs/19); the experiments E2–E5, A1 and A2; the pilot with the client's portal; the two pre-defenses and the defense before the committee.

**Before the course or not clear:** what existed before its first day is listed in section 22.9; the day itself is still to be entered.

## 22.8 Milestones

| Milestone | Date | Exit condition | State |
|---|---|---|---|
| Pre-defense 1 | 24 October 2026 | Analysis, requirements, architecture, mock-ups; tag `prob-period-1` | Done |
| Readiness assessment | 23 January 2027 before the committee at the university (known since 27 December; the internal target was 11 January), DIP-24 | Scenario of section 22.5, tag `readiness-1` | In progress |
| WhatsApp iteration | Internal target 15 February 2027 (DIP-17) | TC-24 with a test number | Planned |
| Pre-defense 2 | May 2027 | Results on the final sets, complete thesis text | Planned |
| Final defense | June 2027 | Final release, all experiments, report | Planned |

The weeks of the Capstone course are PA1 week 2, PA2 week 4, MTR week 5, PA3 week 6, PA4 week 8, ETR week 10. The complete package is due at the latest three days before the exam. The dates are added after the deadlines appear in the LMS.

## 22.9 Prior-work snapshot

The syllabus assesses only work done during the course, so the state before it is fixed here.

| Snapshot | Content | Evidence |
|---|---|---|
| 24 October 2026 | Documents 01–11, three diagrams (context, use case, component), three mock-ups, probation report. No application code | Tag `prob-period-1` |
| 8 December 2026 | Documents rewritten for a local model; docs 12–17, more diagrams | Pull request #2 |
| 11–17 December 2026 | Application moved into the repository in parts | Pull requests #3, #4, #17–#24 |

Task DIP-20 is called "Move the prototype into the repository": a part of the code existed before its first commit on 11 December. To be added before the readiness assessment: the date when work on that prototype began, and the first day of the Capstone course, so that the instructor can separate earlier work.

## 22.10 Roles

| Role | Person | Responsibility |
|---|---|---|
| Developer, analyst, tester, project manager | Madiyar Kenzhebayev | All deliverables |
| Supervisor | Zhanna B. Sadirmekova | Review at checkpoints, recorded in docs/11 |
| Domain expert | Sales manager of RUKUS | Rules, borderline cases, labels of a sample |
