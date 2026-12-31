# 24. Plan and progress

State of the tasks and pull requests on 27 December 2026; the indexes of sections 24.7 and 24.8 were calculated on 26 December and are not changed. All dates of tasks come from YouTrack (project DIP: created, due date, state changes), all dates of pull requests from GitHub, in Astana time (UTC+5). The numbers were read through the API and can be checked there. This is the only document with the plan and the state of tasks; docs/10 refers to it.

**What was not recorded.** Working hours were not logged. This document therefore gives hours only as an estimate and uses tasks, pull requests and commits as evidence of progress. Actual effort and cost variance cannot be calculated.

## 24.1 Way of working

One developer, Kanban-like flow with sprint goals: a task in YouTrack → branch `DIP-<n>-…` → pull request with a check → merge → task closed. The sprint field and dated sprints of the YouTrack board were not used; the sprints below group the work by its real dates and by the due dates of open tasks.

## 24.2 Product backlog

Priority: MoSCoW from docs/06, then the YouTrack priority. "New" means that a task is proposed here and not yet in the tracker.

| Order | Item | Task | Priority | Requirement | State | Due date in YouTrack | Pull request |
|---|---|---|---|---|---|---|---|
| 1 | Dialogue core, state machine, lead schema | DIP-14 | Must / Critical | FR-03…06 | Done 14 Dec | 28 Dec | #3, #4 merged |
| 2 | Telegram channel, queue, worker, API | DIP-13 | Must / Major | FR-01, NFR-02 | Done 17 Dec | 21 Dec | #20 merged |
| 3 | CRM adapter, Bitrix24, deal mode | DIP-15, DIP-25 | Must / Major | FR-07 | Done 15 Dec | 4 Jan; none | #17, #18 merged |
| 4 | Database schema and migrations | DIP-21 | Must / Major | FR-03 | Done 21 Dec | 21 Dec | #3 merged |
| 5 | Pilot profile, company field, rules, price list | DIP-26, 29, 31, 32 | Must | FR-04…06, FR-09, FR-10, FR-18 | Done 17–21 Dec | none | #21, #22, #26, #27, #30 merged |
| 6 | Requests are not lost, card follows the customer | DIP-38 | Must | NFR-02, FR-07, FR-08 | Done 25 Dec | none | #46 merged |
| 7 | Baselines and evaluation harness; fair baselines | DIP-18, DIP-39 | Must / Major | FR-06, FR-11 | Done 21 Dec; done 25 Dec | 11 Jan; none | #23, #47 merged |
| 8 | Release `readiness-1` and demonstration | DIP-24 | Must / Critical | All Must | In progress: CI is done, the recording and the tag are open | 23 Jan, before: 11 Jan | #70 merged |
| 9 | Answers in the context of the dialogue | DIP-42 | Must / Major | FR-04, FR-15 | Done 25 Dec | 28 Dec | #56 merged |
| 10 | Simple deal card in Bitrix24 | DIP-43 | Should / Major | FR-07, FR-19 | Done 25 Dec | 28 Dec | #57 merged |
| 11 | Personal data, security scans, pinned images, probe set T4 | DIP-44 | Must / Major | NFR-03, NFR-04, NFR-05 | Done 25 Dec | 28 Dec | #58 merged |
| 12 | Documents for the readiness assessment; TC-17, TC-22, TC-23 | DIP-45 | Must / Major | NFR-01, NFR-02 | Done 25 Dec; TC-22 on the same server only, a second machine stays open in DIP-24 | 28 Dec | #63 merged |
| 13 | Quick messages, repeated orders, Kazakh texts | DIP-46 | Should / Major | FR-21, NFR-06 | Done 25 Dec | 29 Dec | #60 merged |
| 14 | Dialogue engine split into smaller modules | DIP-47 | Should / Normal | NFR-08 | Done 25 Dec | 30 Dec | #64 merged |
| 15 | Ready answers as buttons in Telegram | DIP-48 | Could / Normal | FR-20 | Done 25 Dec | 30 Dec | #65 merged |
| 16 | Forty difficult synthetic dialogues read one by one, corrections of the bot | DIP-49 | Must | FR-04, FR-15, FR-22, FR-23 | Done 25 Dec | 28 Dec | #68 merged |
| 17 | Documents, diagrams, search protocol, draft of the thesis text | DIP-50 | Must | — | Done 25 Dec | 30 Dec | #69 merged |
| 18 | Working instructions, test results, diagrams | DIP-40 | Should | — | Done 25 Dec | none | #48 merged |
| 19 | Ask the customer's name | DIP-41 | Should | FR-04 | Done 25 Dec | none | #50 merged |
| 20 | Model selection experiment E1 | DIP-23 | Should / Major | NFR-06, NFR-10 | In progress | 4 Jan | #40, #45, #51 merged |
| 21 | Dataset and labelling protocol | DIP-16 | Must / Major | FR-06 | In progress | 4 Jan | — |
| 22 | Knowledge base and the RUKUS catalogue | DIP-22 | Should / Major | FR-09, FR-10 | In progress | 28 Dec | #19 merged |
| 23 | CI pipeline in GitHub Actions | DIP-24 | Must | NFR-08 | Done 25 Dec: runs for every pull request and for `main` | 23 Jan, before: 11 Jan | #70 merged |
| 24 | Data residency, consent text, law of RK | DIP-27 | Must | NFR-04 | Open | 15 Feb | — |
| 25 | Baseline metrics at RUKUS | DIP-28 | Should | — | In progress | 15 Feb | — |
| 26 | Evidence: expert discussions, written confirmation | DIP-4 | Critical | — | In progress, overdue | 7 Nov | — |
| 27 | Supervisor feedback log | DIP-12 | Normal | — | In progress, overdue | 7 Nov | #16 merged |
| 28 | WhatsApp channel | DIP-17 | Must, iteration 2 | FR-02 | Open; adapter tested with a fake server | 15 Feb | — |
| 29 | Experiments A1, A2 and E3 | DIP-58, DIP-59 | Should | NFR-10 | Done 28 Dec | 6 Jan; 8 Jan | #89, #93 merged |
| 30 | Experiments E2, E4, E5 | New | Should | NFR-07, NFR-10 | Planned for the final stage | — | — |
| 31 | Final thesis text, slides, contribution statement | New | Must | — | Drafts begun in DIP-50 | — | — |
| 32 | Requests in the manner of customers in Kazakhstan | DIP-60 | Should / Major | FR-04, FR-06, FR-23 | Done 26 Dec | 29 Dec | #81 merged |
| 33 | New held-out set test5 and its runs | DIP-56, DIP-57 | Must | FR-06, FR-11 | Done 26 Dec | 4 Jan; 5 Jan | #82 merged |
| 34 | Documents after the merge | DIP-51 | Should | — | Done 26 Dec | 26 Dec | #83 merged |
| 35 | First reply under 10 seconds | DIP-52 | Must | NFR-01 | Done 27 Dec | 27 Dec | #84 merged |
| 36 | Limit of messages from one customer, note about failed logins | DIP-53 | Should | NFR-02, NFR-03 | Done 27 Dec | 28 Dec | #85 merged |
| 37 | Typing errors in Latin letters | DIP-54 | Should | FR-23 | Done 28 Dec | 29 Dec | #86 merged |
| 38 | Newer images of PostgreSQL, Redis and Qdrant | DIP-55 | Should | NFR-03 | Done 28 Dec | 30 Dec | #87 merged |
| 39 | Tests with real PostgreSQL, Redis and Qdrant, clean installation in GitHub Actions | DIP-62 | Should | NFR-02, NFR-08 | Done 28 Dec | 29 Dec | #91 merged |
| 40 | Words that call the manager | DIP-61 | Must | FR-08 | Done 28 Dec | 28 Dec | #97 merged |
| 41 | Questions of customers about materials | DIP-63 | Should | FR-09, NFR-06 | Done 28 Dec | 30 Dec | #98 merged |
| 42 | Defects found by the review before the release | DIP-66 | Must | NFR-02, FR-08, FR-23 | Done 28 Dec | 5 Jan | #99 merged |
| 43 | Held-out set test6 for the handoff and its runs | DIP-65 | Must | FR-08 | Done 28 Dec | 5 Jan | #101 merged |
| 44 | One state of numbers and figures | DIP-64 | Should | — | Done 29 Dec | 31 Dec | #102 merged |
| 45 | Pages of the manufacturers in the knowledge base, check of statements about fire and temperature | DIP-67 | Should | FR-09 | Open | 6 Jan | — |
| 46 | The number of sheets is not a second thickness in the card | DIP-68 | Must | FR-06, FR-23 | Done 29 Dec | 28 Dec | #104 merged |
| 47 | Defects found by new dialogues before the demonstration | DIP-69 | Must | FR-06, FR-08, FR-23 | Done 29 Dec | 30 Dec | #106 merged |
| 48 | Demonstration of 12 steps without the client's data | DIP-70 | Must | FR-04, FR-08, NFR-02 | Done 29 Dec | 29 Dec | #108 merged |
| 49 | A separate question about a person | DIP-71 | Must | FR-08 | Done 29 Dec | 4 Jan | #110 merged |
| 50 | Failures on real containers | DIP-72 | Must | NFR-02 | Done 30 Dec | 12 Jan | #112 merged |
| 51 | Help for a customer who does not know the material | DIP-73 | Must | FR-04 | In review | 31 Dec | #114 open |

Done and not listed: DIP-1…3 and DIP-5…11 (pre-defense 1), DIP-19 and DIP-20 (documents, moving the code; #2, #3), DIP-30 (several clients on one server; #24), DIP-33…37 (unusual messages, Telegram commands, advice, typos, server upkeep; #32, #34, #36, #39, #41).

**State of all 73 tasks on 31 December:** 62 done, 1 in review, 7 in progress, 3 open.

### PA3 priority subset

The syllabus asks for an agreed priority subset for PA3 (integrated implementation, week 6); other functions may be finished before ETR. **This is a proposal of the author's documents; the instructor has not agreed to it yet.** Rule: all requirements with the priority Must that do not need an outside party, plus the Should and Could requirements whose code is already in `main`.

| Group | Requirements | First version in `main` | Later changes, all merged on 25 and 26 December |
|---|---|---|---|
| Must: dialogue and lead | FR-01, FR-03, FR-04, FR-05, FR-06 | Yes (#3, #4, #20, #21, #27, #46) | #56, #60, #64, #68, #81 |
| Must: CRM and handoff | FR-07, FR-08, FR-16 | Yes (#17, #18, #34, #45, #46) | Simple deal card: #57 |
| Must: strict price list | FR-18 | Yes (#30, #36, #39) | — |
| Must: correction, cancellation, deletion | FR-15, FR-17 | The first version (#46); `/delete` of the customer and the manager (#34, #46) | Cancellation answered and closed by the agent: #56; deletion in free words: #68 |
| Must: non-functional | NFR-01, 02, 03, 05, 06, 09 | Yes (#46, #45, #24) | Erasure after a set time (NFR-04): #58; proofs in docs/16 and 21: #63, #69; CI: #70 |
| Should and Could already in `main` | FR-09, FR-10, FR-11, FR-12, FR-13, NFR-08 | Yes (#19, #20, #23, #46) | — |

**Not in the subset:** FR-02 (WhatsApp, iteration 2, needs a number of the client); FR-19 to FR-23, which came later and are in `main` since 25 December (#57, #60, #65, #68); NFR-07 and NFR-10, which are measurements; FR-14 is outside this release. A green CI run exists since 25 December (#70). What PA3 also needs and does not exist yet: a reviewed pull request and a release tag.

## 24.3 Sprints

| Sprint | Dates | Goal | Result |
|---|---|---|---|
| S0. Pre-defense 1 | 12–24 Oct | Analysis, requirements, architecture, mock-ups | DIP-1…3, DIP-5…11 closed; tag `prob-period-1` |
| — | 25 Oct – 7 Dec | No sprint recorded | Supervisor's review on 9 Nov (GitHub #1); no commits, no closed tasks |
| S1. Core in the repository | 8–13 Dec | Local model documents; agent core | 1 task closed, 3 pull requests merged, 10 opened |
| S2. Pilot profile and integration | 14–20 Dec | Telegram, Bitrix24, B2B profile, manager's rules | 6 tasks closed, 9 pull requests merged |
| S3. Price list, reliability, evaluation | 21–27 Dec, not finished | Strict price list, no lost requests, held-out runs, documents for the readiness assessment | By 26 Dec 25 tasks closed, 25 pull requests opened, 26 merged (#26 and #27 were opened the week before), 1 waits |
| S4. Readiness (plan) | 28 Dec – 23 Jan | Backlog items 8 and 20–22, 29, 33–38 | — |
| S5. WhatsApp and real data (plan) | 24 Jan – 15 Feb | Items 24, 25, 28 | — |
| S6. Experiments and thesis (plan) | 16 Feb – May | Items 30, 31 | — |

```mermaid
gantt
  title Stage 2: actual work and plan
  dateFormat YYYY-MM-DD
  axisFormat %d %b
  tickInterval 1week
  section Done
  DIP-19 documents     :done, 2026-12-08, 1d
  DIP-14 agent core    :done, 2026-12-11, 2026-12-14
  DIP-20 move to repo  :done, 2026-12-11, 2026-12-21
  DIP-15, 25 CRM       :done, 2026-12-12, 2026-12-15
  DIP-13 Telegram      :done, 2026-12-12, 2026-12-17
  DIP-26, 29 profile   :done, 2026-12-12, 2026-12-17
  DIP-18 evaluation    :done, 2026-12-14, 2026-12-21
  DIP-31 to 35 rules   :done, 2026-12-14, 2026-12-21
  DIP-36, 37           :done, 2026-12-23, 2026-12-24
  DIP-38 to 50         :done, 2026-12-24, 2026-12-25
  DIP-60 local requests :done, 2026-12-25, 2026-12-26
  DIP-51, 56, 57 test5 :done, 2026-12-25, 2026-12-26
  section Open
  DIP-52 to 55 small tasks :active, 2026-12-26, 2026-12-30
  DIP-58, 59 experiments :active, 2026-12-26, 2027-01-08
  DIP-61 to 66 checks and corrections :active, 2026-12-26, 2027-01-05
  DIP-22 knowledge base :active, 2026-12-14, 2026-12-28
  DIP-16, 23 data, E1  :active, 2026-12-11, 2027-01-04
  DIP-24 readiness-1   :crit, 2027-01-04, 2027-01-23
  DIP-17 WhatsApp      :2027-01-24, 2027-02-15
```

## 24.4 Effort estimate (three-point method)

E = (O + 4M + P) / 6, standard deviation σ = (P − O) / 6; O, M, P are optimistic, most likely and pessimistic hours. **These are planning figures made on 25 December 2026, not records.** The original plan of October had dates but no hours. Finished packages are estimated only to show the size of the project; they must not be read as time spent.

**Until the readiness assessment**

| Work package | O | M | P | E, h | σ |
|---|---|---|---|---|---|
| Merge open work, update tracker and documents | 3 | 5 | 10 | 5.5 | 1.2 |
| CI pipeline enabled and green | 1 | 3 | 8 | 3.5 | 1.2 |
| Clean installation TC-22, restore TC-23 | 3 | 6 | 14 | 6.8 | 1.8 |
| Performance TC-17, probe set T4, configuration check TC-20 | 3 | 6 | 12 | 6.5 | 1.5 |
| Secret, dependency and static scans with fixes | 3 | 6 | 14 | 6.8 | 1.8 |
| Dialogue fixes found in tests | 8 | 16 | 32 | 17.3 | 4.0 |
| Consent text, deletion of contact data | 3 | 6 | 12 | 6.5 | 1.5 |
| Rehearsal, recording, slides, tag `readiness-1` | 6 | 10 | 18 | 10.7 | 2.0 |
| **Total** | | | | **64** | **5.8** |

**From the readiness assessment to the final defense**

| Work package | O | M | P | E, h | σ |
|---|---|---|---|---|---|
| WhatsApp with a real number | 12 | 24 | 50 | 26.3 | 6.3 |
| Real dialogues T1: consent, anonymisation, labels | 12 | 24 | 48 | 26.0 | 6.0 |
| New held-out set and final runs, E2–E5, A1, A2 | 20 | 36 | 70 | 39.0 | 8.3 |
| Pilot with a test portal and fixes | 15 | 30 | 60 | 32.5 | 7.5 |
| Thesis text in LaTeX, 40–50 pages, three abstracts | 50 | 80 | 130 | 83.3 | 13.3 |
| Slides, contribution statement, defence preparation | 12 | 20 | 35 | 21.2 | 3.8 |
| **Total** | | | | **228** | **19.9** |

**Finished packages (size only)**

| Work package | O | M | P | E, h | σ |
|---|---|---|---|---|---|
| Analysis, literature, comparisons, requirements | 35 | 55 | 90 | 57.5 | 9.2 |
| Architecture and diagrams | 15 | 25 | 45 | 26.7 | 5.0 |
| Core, channels, queue, database | 60 | 100 | 170 | 105.0 | 18.3 |
| CRM adapter and handoff | 20 | 35 | 65 | 37.5 | 7.5 |
| Pilot rules, price list, Kazakh | 30 | 50 | 90 | 53.3 | 10.0 |
| Evaluation harness, sets, runs | 30 | 50 | 85 | 52.5 | 9.2 |
| Deployment and documentation | 20 | 35 | 60 | 36.7 | 6.7 |
| **Total** | | | | **369** | **27.0** |

A part of the first table was finished on 25 and 26 December: the merge of the open work, the CI pipeline, the scans, the probe set T4, TC-20, the clean installation on the same server and the restore of the database into an empty copy. Hours were not recorded, so the estimate is left as it was made; the remaining work is smaller.

Range for the readiness work with 95% confidence, if the packages are independent: 52–75 hours. From 28 December to 23 January there are 27 days, so the plan needs about 2.3 hours a day. The date of the committee became known on 27 December; before that the target was 11 January. No new functions are added after 16 January, and the working bot is not changed after 20 January. The course gives 150 hours in total; the diploma project is larger than the course, so only the part agreed with the instructor belongs to it.

**Cost plan** at the assumed rate of 3 000 ₸ per hour (docs/23, A1): readiness 192 000 ₸; from readiness to the final defense 684 000 ₸. Risk reserve by EMV: 400 497 ₸ (docs/23). The equipment already exists; the optional GPU costs 160–185 thousand ₸ (docs/05). The actual cost was not recorded.

## 24.5 Plan and fact by task

"First plan" is docs/10 in the tag `prob-period-1` (24 October). "New plan" is the due date set in YouTrack on 8 December, when the tasks were planned again for the local model. "Closed" is the change to Done. Positive difference = later than planned.

| Task | Summary | First plan | New plan | Closed | Days to first plan | Days to new plan |
|---|---|---|---|---|---|---|
| DIP-1 | Create repository and README | 13 Oct | — | 24 Oct | +11 | — |
| DIP-2 | Set up YouTrack and create tasks | 13 Oct | — | 24 Oct | +11 | — |
| DIP-3 | Project proposal | 13 Oct | — | 24 Oct | +11 | — |
| DIP-4 | Evidence: expert discussions and client agreement | 20 Oct | 7 Nov | — | open, +67 | open, +49 |
| DIP-5 | Literature review and source papers | 22 Oct | — | 24 Oct | +2 | — |
| DIP-6 | Existing systems comparison | 22 Oct | — | 24 Oct | +2 | — |
| DIP-7 | Technology comparison | 20 Oct | — | 24 Oct | +4 | — |
| DIP-8 | Requirements specification | 20 Oct | — | 24 Oct | +4 | — |
| DIP-9 | Architecture diagrams | 22 Oct | — | 24 Oct | +2 | — |
| DIP-10 | Prototype | 22 Oct | — | 24 Oct | +2 | — |
| DIP-11 | Verification and evaluation plan | 22 Oct | — | 24 Oct | +2 | — |
| DIP-12 | Process supervisor feedback | 24 Oct | 7 Nov | — | open, +63 | open, +49 |
| DIP-13 | Telegram gateway skeleton | 7 Nov | 21 Dec | 17 Dec | +40 | -4 |
| DIP-14 | Agent core: state machine and schema validation | 21 Nov | 28 Dec | 14 Dec | +23 | -14 |
| DIP-15 | CRM adapter interface, mock CRM, Bitrix24 adapter | 28 Nov | 4 Jan | 15 Dec | +17 | -20 |
| DIP-16 | Dataset and labeling protocol | 5 Dec | 4 Jan | — | open, +21 | open, not due |
| DIP-17 | WhatsApp channel | 12 Dec | 15 Feb | — | open, +14 | open, not due |
| DIP-18 | Baselines and evaluation harness | 19 Dec | 11 Jan | 21 Dec | +2 | -21 |
| DIP-19 | Documentation update for the local model and product documentation | — | 8 Dec | 8 Dec | — | 0 |
| DIP-20 | Move the prototype into the repository | — | 14 Dec | 21 Dec | — | +7 |
| DIP-21 | PostgreSQL schema and migrations | — | 21 Dec | 21 Dec | — | 0 |
| DIP-22 | Knowledge-base ingestion and the RUKUS catalog | — | 28 Dec | — | — | open, not due |
| DIP-23 | Model selection experiment E1 | — | 4 Jan | — | — | open, not due |
| DIP-24 | Release readiness-1 and demo | — | 23 Jan (before: 11 Jan) | — | — | open, not due |

DIP-4 and DIP-12 had the due date 7 November in YouTrack from the start. DIP-1…11 were entered into YouTrack on 24 October between 19:23 and 19:27 and closed in the same minute, so 24 October is the date of registration. By git, the repository exists since 12 October and documents 01–11 were committed on 24 October.

DIP-25…67 were added from 12 December on from the supervisor's review, the answers of the pilot client and tests.

| Group | Tasks | Due date | State |
|---|---|---|---|
| Closed | DIP-25 (15 Dec), DIP-26 and DIP-29 (17 Dec), DIP-30…35 (21 Dec), DIP-36 and DIP-37 (24 Dec) | none | Done; no variance can be given |
| Closed after the merge | DIP-38…41 (25 Dec) | none | Done; no variance can be given |
| Closed after the merge | DIP-42…45, DIP-49 | 28 Dec | Done 25 Dec, 3 days early |
| Closed after the merge | DIP-46; DIP-47, DIP-48, DIP-50 | 29 Dec; 30 Dec | Done 25 Dec, 4 and 5 days early |
| Closed after the merge | DIP-60 | 29 Dec | Done 26 Dec, 3 days early |
| Closed after the merge | DIP-51; DIP-56, DIP-57 | 26 Dec; 4 and 5 Jan | Done 26 Dec, the last two 9 and 10 days early |
| Pull request open | DIP-52…55; DIP-58, DIP-59 | 27–30 Dec; 6 and 8 Jan | In review |
| Pull request open | DIP-61…66 | see 24.2 | Entered on 26 and 27 December, in review |
| Later | DIP-27, DIP-28 | 15 Feb | Open; in progress |

The due dates of DIP-42…50 and DIP-60 were set on the day when the tasks were entered, so "early" says little about the planning.

**15 of the 67 tasks have no due date:** DIP-25, 26 and DIP-29…41.

## 24.6 Burndown

| Date | Tasks in total | Closed | Open | Change |
|---|---|---|---|---|
| 24 Oct | 18 | 10 | 8 | 18 tasks entered, 10 closed at once |
| 8 Dec | 24 | 11 | 13 | +6 tasks, 1 closed |
| 12 Dec | 30 | 11 | 19 | +6 tasks (review, pilot client) |
| 14 Dec | 31 | 12 | 19 | +1, 1 closed |
| 15 Dec | 31 | 14 | 17 | 2 closed |
| 17 Dec | 32 | 17 | 15 | +1, 3 closed |
| 21 Dec | 35 | 26 | 9 | +3, 9 closed |
| 23 Dec | 37 | 26 | 11 | +2 |
| 24 Dec | 41 | 28 | 13 | +4, 2 closed |
| 25 Dec | 60 | 41 | 19 | +19, 13 closed after the merge |
| 26 Dec (17:00) | 60 | 42 | 18 | 1 closed |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#9aa5b1, #1f5fa8"}}}}%%
xychart-beta
  title "Burndown: all tasks (grey) and open tasks (blue)"
  x-axis ["24 Oct", "8 Dec", "12 Dec", "14 Dec", "15 Dec", "17 Dec", "21 Dec", "23 Dec", "24 Dec", "25 Dec", "26 Dec"]
  y-axis "Tasks" 0 --> 65
  line [18, 24, 30, 31, 31, 32, 35, 37, 41, 60, 60]
  line [8, 13, 19, 19, 17, 15, 9, 11, 13, 19, 18]
```

The distances on the horizontal axis are not proportional to time: between 24 October and 8 December nothing changed. The open count does not fall to zero because the scope grew from 18 to 60 tasks (+42) while 42 were closed. Of the 18 open tasks, 2 wait for a merge.

## 24.7 Velocity

| Week (Mon–Sun) | Tasks closed | Pull requests opened | Pull requests merged | Commits | of them without merge commits |
|---|---|---|---|---|---|
| 12 Oct – 18 Oct | 0 | 0 | 0 | 2 | 2 |
| 19 Oct – 25 Oct (registration of finished tasks) | 10 | 0 | 0 | 4 | 4 |
| 26 Oct – 6 Dec (six weeks) | 0 | 0 | 0 | 0 | 0 |
| 7 Dec – 13 Dec | 1 | 10 | 3 | 39 | 36 |
| 14 Dec – 20 Dec | 6 | 5 | 9 | 22 | 13 |
| 21 Dec – 27 Dec (until 26 Dec, 17:00) | 25 | 25 | 26 | 123 | 94 |
| **Total** | **42** | **40** | **38** | **190** | **149** |

Commits are counted on `main` at `2c8ae0c` (merge of #81). 92 of the 190 commits are from 25 December. The number is larger than the number of changes, because the same correction was carried into several waiting branches and appears there under the same message. The size of the work is seen better in the pull requests than in the number of commits.

From 7 to 26 December, 32 tasks were closed in 20 days: about **11 tasks per week**. The tasks differ in size, nine were closed on one day (21 December) in one update of the tracker and thirteen on 25 December after the merge of waiting work, so the number shows the flow of closed work, not the speed of coding. DIP-33, DIP-34 and DIP-35 were entered and closed on the same day; their first commits are from 17 to 21 December.

At this pace the 18 open tasks would need less than two weeks, but six of them (DIP-4, 12, 16, 17, 27, 28) also depend on other people, and new tasks came just as fast: 36 from 12 to 25 December. The scope must therefore be frozen until the readiness assessment.

## 24.8 Schedule variance and reasons

**Formula.** Every task counts as one unit, because hours were not recorded. PV is the number of tasks that were due by the date, EV the number of tasks closed by the date, both only among tasks with a due date. **SPI = EV / PV**; 1 means that as many tasks are closed as planned. Date of the calculation: 26 December 2026. Tasks without a due date (DIP-25, 26, 29…41) are not in the index.

| Indicator | First plan (24 October) | Plan in YouTrack (due dates of 26 December) |
|---|---|---|
| Tasks due by 26 December (PV) | 18 (DIP-1…18) | 17 (DIP-1…13, 19, 20, 21, 51) |
| Closed among these tasks | 14 | 14; open are DIP-4, DIP-12 and DIP-51, which is due on this day |
| Share of the due tasks that are closed | 14 / 18 = 78% | 14 / 17 = 82% |
| Closed before they were due | — | 13 (DIP-14, 15, 18, 42…50, 60) |
| Closed tasks of the plan (EV) | 14 | 14 + 13 = 27 |
| **SPI = EV / PV** | **14 / 18 = 0.78** | **27 / 17 = 1.59**; without DIP-42…50 and DIP-60: 17 / 17 = 1.00 |

The second index must not be read as "ahead of the plan". The due dates were set again on 8 December, and ten tasks were entered and closed within two days with a due date a few days later; without them it is 1.00. **Against the first plan the project is behind schedule**, and this is the index to be used for the whole project.

| Question | Value |
|---|---|
| Due tasks closed on or before their due date by the tracker | 3 of 17 (DIP-13, DIP-19, DIP-21) |
| Closed after their due date | 11: DIP-1…3 and DIP-5…11 (2 to 11 days; these are the dates of registration, section 24.5), DIP-20 (7 days) |
| Due and still open | 3: DIP-4 and DIP-12, 49 days; DIP-51, due on this day |
| Closed before their due date | DIP-13, DIP-14, DIP-15, DIP-18: 4, 14, 20 and 21 days early; DIP-42…50 and DIP-60: 3 to 5 days |
| Delay of the first four against the first plan | +40, +23, +17, +2 days; +20.5 on average |
| Work added after the first plan | 42 tasks: the scope grew from 18 to 60 |

The cost index (CPI) and the effort variance are **not given**: they need actual hours, and hours were not recorded.

**Reasons that are recorded:**

1. *Decision to run the model locally.* Documents, architecture and evaluation plan were rewritten on 8 December (DIP-19, pull request #2).
2. *Supervisor's review of 9 November* (GitHub issue #1): qualification rules, a live scenario, a baseline and equal conditions for the comparison were added.
3. *Change of the pilot client* in December from a plumbing supplier to TOO «RUKUS»: new profile, B2B fields, deal mode in Bitrix24 (DIP-25, 26, 29, 31, 32).
4. *Problems found in tests, in the held-out sets and in dialogues read by hand*: DIP-33…39, DIP-42, DIP-46, DIP-49, DIP-60.
5. *Preparation for the readiness assessment*: DIP-40, DIP-44, DIP-45, DIP-50…55.

**Not recorded:** the repository and the tracker have no events between 25 October and 7 December except the supervisor's review. The reasons above do not cover this period; the explanation is to be added before the readiness assessment.

**Effect on milestones.** The first plan had the core of the system in November; it was closed on 14–21 December. The reserve was taken from the WhatsApp channel, which moved from 12 December to 15 February.

## 24.9 Efficiency and next control points

| Question | Evidence |
|---|---|
| Is finished work integrated? | 38 of 40 pull requests merged, 1 open (#82), 1 closed without a merge (#29, replaced by #30). `main` is the version that runs on the server |
| Is work waiting? | Pull requests #26 and #27 waited from 15 to 21 December. Twelve from 24 and 25 December were merged together on 25 December; since then the longest wait was nine hours (#81) |
| Is quality checked before the merge? | Tests, ruff and mypy are run locally before every pull request and, since #70, in GitHub Actions; all five runs until now are green. No pull request has a recorded review yet |

Rules for the next sprint: every task gets a due date, an acceptance criterion and a link to the evidence; hours are logged from 28 December in the YouTrack field "Spent time", so that effort variance can be calculated later; at most three tasks in progress; a pull request is merged within two days; new functions wait until `readiness-1` is tagged. The plan is compared with the fact at each checkpoint with the supervisor.
