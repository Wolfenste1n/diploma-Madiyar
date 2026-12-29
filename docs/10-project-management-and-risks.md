# 10. Project management and risks

State on 26 December 2026. This section describes how the work is organised. The current plan, dates and progress are kept in one place, [docs/24](24-plan-and-progress.md), the milestones in [docs/22](22-project-charter.md) (section 22.8) and the risks with costs in [docs/23](23-risk-register.md).

## 10.1 Repository and tracker

- Git repository: [github.com/Wolfenste1n/diploma-Madiyar](https://github.com/Wolfenste1n/diploma-Madiyar). The version of pre-defense 1 is the tag [prob-period-1](https://github.com/Wolfenste1n/diploma-Madiyar/tree/prob-period-1); the next tag is `readiness-1`. What changed since then is listed in [CHANGELOG.md](../CHANGELOG.md).
- YouTrack project DIP: [madiyar-diploma.youtrack.cloud](https://madiyar-diploma.youtrack.cloud/dashboard?id=177-0). The project is not public: a reader needs an account.
- Conventions: branch `DIP-<n>-<slug>`, commit message `DIP-<n>: <what changed>`, a pull request that references the YouTrack task and states how the work was checked; the supervisor reviews significant changes at checkpoints. One tag per submission.

## 10.2 Responsibilities

| Who | Responsibility |
|---|---|
| Student (Madiyar Kenzhebayev) | Analysis, design, code, evaluation, documentation, all YouTrack tasks |
| Supervisor (Zhanna B. Sadirmekova) | Reviews key deliverables at agreed checkpoints |
| Two representatives of the pilot client | Answers about the process and the rules, price list; later labels of a sample and consent for dialogues |
| Domain experts | Discussions in October |

The contribution of the student with evidence is described in [docs/31](31-contribution-statement.md).

## 10.3 Task plan

The table that stood here was the plan of 24 October. It is kept in the tag `prob-period-1` and as [DIP_task_plan.pdf](DIP_task_plan.pdf). Its dates are compared with the fact in [docs/24, section 24.5](24-plan-and-progress.md#245-plan-and-fact-by-task); the full list of tasks with state, due date and pull request is the backlog in [docs/24, section 24.2](24-plan-and-progress.md#242-product-backlog).

On 26 December 2026: 60 tasks, 42 done, 2 in review, 8 in progress, 8 open. Schedule index against the first plan: 14 of 18 tasks, SPI 0.78 (docs/24, section 24.8).

## 10.4 Milestones

The dates and the exit conditions are those of docs/22, section 22.8.

| Milestone | Date | State |
|---|---|---|
| Pre-defense 1 | 24 October 2026 | Done, tag `prob-period-1` |
| Readiness assessment | 23 January 2027 before the committee at the university (known since 27 December; the internal target was 11 January) | In progress |
| WhatsApp iteration | Internal target 15 February 2027 | Planned |
| Pre-defense 2 | May 2027 | Planned |
| Final defense | June 2027 | Planned |

What moved: the core of the system was planned for November and was finished on 14–21 December; WhatsApp was planned for 12 December and moved to 15 February. The reasons that are recorded are in docs/24, section 24.8.

## 10.5 Risks

This is the first, qualitative list (24 October and 8 December). The working register with probabilities, costs, triggers and the reviews of 25 and 26 December is docs/23; the last column shows where each risk is now.

<!-- widths: 6,28,10,10,34,12 -->
| ID | Risk | Likelihood | Impact | Mitigation | Now in docs/23 |
|---|---|---|---|---|---|
| R1 | The model invents prices or stock | Medium | High | Prices written by code from the price list; reply checks; unsupported-claim metric | RK-01 |
| R2 | Prompt injection through customer text | Medium | High | The model has no tools; only code writes to the CRM; output validation, probe set | RK-02 |
| R3 | WhatsApp onboarding or template rules delay the channel | High | Medium | Telegram first; WhatsApp in the second iteration | RK-03 |
| R4 | Not enough real dialogues for evaluation | Medium | High | Synthetic sets; limits stated openly | RK-04 |
| R5 | Personal data in dialogues | Medium | High | Own server, limited storage time, deletion on request; written consent before real dialogues are used | RK-05 |
| R6 | Client or experts unavailable | Medium | Medium | Two contacts at the client; document the limitation | RK-06, RK-18 |
| R7 | Scope too large for one student | Medium | High | Work in iterations; Instagram and reading of photos stay out | RK-07 |
| R8 | Local model latency above target | Medium | Medium | Model size chosen in E1; option H3 (12 GB GPU) | RK-08 |
| R9 | Dependence on one model or vendor | Medium | Medium | LLM, channel and CRM behind interfaces; model chosen by configuration | here |
| R10 | The local model is not good enough in Russian or Kazakh | Medium | High | Several candidates in E1; retrieval and validation; prepared Kazakh answers | RK-09 |
| R11 | The computer with the model is off during tests or the demo | Medium | Medium | Since December the model runs on the home server itself; option H3 | RK-10, RK-11 |
| R12 | A model update changes results | Low | Medium | Model version and digest pinned and stored with every answer | here |
| R13 | Real data reaches a rented GPU or the hosted reference model | Low | High | Separate evaluation config with synthetic sets only; set T1 never leaves own servers | RK-05 |

## 10.6 Dependencies

Bitrix24 plan with REST API and webhooks (now a demo portal with a limited period); WhatsApp Business account; the home server; a small budget if a hosted reference model or a rented GPU is used in experiments; written consent of the client and its customers for dialogue data; supervisor availability for checkpoints.

## 10.7 Next steps

1. Merge the waiting pull requests in their order (docs/24, section 24.2): DIP-52 to DIP-55, DIP-58, DIP-59 and DIP-61 to DIP-66.
2. Set the tag `readiness-1` (DIP-24). The CI workflow runs since 25 December.
3. Move the demonstration to a new Bitrix24 portal before the present one ends (RK-12), rehearse and record it.
4. Ask the two representatives of the client one common question about the rules (RK-18) and agree on the count of chats (DIP-28).
5. Repeat the installation on a second machine (TC-22, DIP-24); experiments E2, E4 and E5 (A1, A2 and E3 are done: DIP-58, DIP-59).
