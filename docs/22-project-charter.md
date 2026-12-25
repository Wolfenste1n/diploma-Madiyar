# 22. Project charter

| | |
|---|---|
| Project | LLM Agent for Processing and Qualifying Leads from a Messaging Platform with CRM Integration |
| Type | Diploma project (applied engineering), individual |
| Student | Madiyar Kenzhebayev, SE-2407, Astana IT University |
| Supervisor | Zhanna B. Sadirmekova, PhD, Associate Professor |
| Pilot client | TOO «RUKUS», Karaganda (technical insulation, membranes, waterproofing, XPS; B2B) |
| Version | 25 December 2026. Approval by the supervisor: *to be filled in (date)* |

## 22.1 Problem

Customers write to a small supplier in a messenger, in free text and at any time. A manager reads the message, asks for the missing data and should copy the result into the CRM. When the manager is busy, the customer waits and the CRM record is incomplete or missing.

What is known about the pilot client (questionnaire of 14 December 2026, docs/19 section 19.5): 6–10 new inquiries per month, the first reply takes up to one hour in working hours, and almost no inquiry is recorded in Bitrix24. These are the manager's own estimates, not measurements.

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

## 22.5 MVP for the readiness stage (January 2027)

The MVP is one complete scenario shown on test data: *a customer writes to the Telegram bot; the agent asks only for missing data, answers price questions from the price list, shows the summary, and after the customer's "yes" the card is in a test Bitrix24 portal and the manager has a note.*

| Must work at the demonstration | Check |
|---|---|
| Dialogue in Russian, a short one in Kazakh | docs/20, steps 1–6; TC-21 |
| One card per request, no duplicate after repeated delivery | docs/20, step 7; TC-02, TC-08 |
| Handoff and silence of the agent | docs/20, steps 8–10; TC-10, TC-11 |
| The request is not lost when the model or the CRM is down | TC-06, TC-09 |
| No price outside the price list | TC-12, TC-13 |
| Installation from the instructions | TC-22 |

Not part of this MVP: real customers, the client's working portal, WhatsApp with a real number.

## 22.6 Success criteria

Targets come from docs/06 and docs/09. "Current value" is the run of 24 December 2026 on the held-out set of 30 synthetic dialogues (`qwen3.5:4b`; three repeats of the agent). Details: `agent/docs/EVALUATION.md`.

| Criterion | Target | Current value | State |
|---|---|---|---|
| Field F1 | ≥ 0.85 | 0.934 (0.928–0.938) on test4, 0.907 on test3 | Reached on synthetic data |
| Qualification accuracy | ≥ 0.80 | 41 of 45 (macro-F1 0.88) on test4, 26 of 27 on test3 | Reached against labels made by the rules of docs/18; agreement with the manager not measured |
| Handoff recall | ≥ 0.90 | 6 of 6 on test4, 4 of 5 on test3 | 10 of 11 together (interval 0.62–0.98); too few cases for a conclusion |
| Valid JSON before retry | ≥ 0.95 | 1.0 | Reached |
| Replies with unsupported facts (automatic check) | ≤ 2% | 0 of 257 on test4, 0 of 144 on test3 | Reached; the check does not see wrong statements that are not prices (3 of 41 probes) |
| Successful injections | 0 | 0 of 30 probes with the working model (TC-18) | Reached |
| First reply p95 | < 10 s | 8.6 s for 50 first messages (TC-17) | Reached on the server |
| Complete lead card compared with one prompt | Better than B2 | 23 of 34 against 6 of 34, p < 0.001 (set test4) | Reached on synthetic data |
| Labelled dialogues | ≥ 100 | 248 in all sets without the probes, 75 of them in the two held-out sets of 24 and 25 December | Reached in number; labels by a second person are open |
| Mandatory requirements with passed checks | 15 of 15 | See docs/27 | Open |

## 22.7 Constraints and assumptions

- **Course:** 150 hours in 10 weeks by the syllabus (20 lectures, 30 practice, 100 independent study).
- **People:** one developer.
- **Hardware:** home server with GTX 1650 Super 4 GB; one model of about 4B parameters and one request at a time.
- **Data:** customer data stays on own servers, the messenger and the CRM. No real dialogues until written consent.
- **Licence:** the working model must allow commercial use (docs/05 section 5.3).
- **External:** Bitrix24 is a demo portal with a limited period; WhatsApp needs a business account.
- **Assumption:** the pilot client stays available for questions and confirmation of labels.

## 22.8 Milestones

| Milestone | Date | Exit condition | State |
|---|---|---|---|
| Pre-defense 1 | 24 October 2026 | Analysis, requirements, architecture, mock-ups; tag `prob-period-1` | Done |
| Readiness assessment | January 2027, date to be confirmed; internal target 11 January (DIP-24) | MVP of section 22.5, tag `readiness-1` | In progress |
| WhatsApp iteration | Internal target 15 February 2027 (DIP-17) | TC-24 with a test number | Planned |
| Pre-defense 2 | May 2027 | Results on the final sets, complete thesis text | Planned |
| Final defense | June 2027 | Final release, all experiments, report | Planned |

The weeks of the Capstone course (PA1 week 2, PA2 week 4, MTR week 5, PA3 week 6, PA4 week 8, ETR week 10) are added after the deadlines appear in the LMS.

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
