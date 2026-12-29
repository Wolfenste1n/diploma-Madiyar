# 1. Project proposal

First version: October 2026 (tag `prob-period-1`). Updated on 25 December 2026 for the pilot client TOO «RUKUS» and for the work done since then.

**Project title.** Development of an LLM Agent for Processing and Qualifying Leads from a Messaging Platform with CRM Integration

- Russian: Разработка LLM-агента для обработки и квалификации лидов из мессенджера с интеграцией в CRM-систему
- Kazakh: Мессенджер арқылы келіп түскен лидтерді өңдеу және саралау үшін CRM жүйесімен біріктірілген LLM-агентін әзірлеу

**Team.** Individual project. Student: Madiyar Kenzhebayev, group SE-2407, Astana IT University (AITU).

**Supervisor.** Zhanna B. Sadirmekova, PhD, Associate Professor.

**Topic status.** Approved by the supervisor; committee approval pending.

## 1.1 Problem statement

Small businesses receive leads through messengers (Telegram, WhatsApp) in free text and at any hour. A manager reads each message, asks follow-up questions (what product, what size, how much, how urgent, which city) and copies the result into a CRM by hand. Two different situations were found (docs/02):

- **Many messages.** The founder of a plumbing supplier and the founder of a marketing agency reported that a manager cannot answer everything in time, so leads wait. This is reported by them, not measured.
- **Few but valuable requests.** The pilot client RUKUS sells to companies. Its two representatives estimate 6–10 and 0–2 new chats per month, and almost none of them is written into the CRM. Here the agent does not remove an overload. Its value is a complete record of every request, a first answer when nobody is at the phone, and the same questions and rules each time.

Rule-based chatbots cover only fixed scripts and fail on free-form questions. Commercial AI agents exist, also in Kazakhstan, but none of the reviewed vendors publishes a measured quality of lead qualification together with the method and the data (section 4).

**What follows for the project.** With so few requests a saving of working hours cannot be shown at this client. Success is therefore measured by the completeness and correctness of the card, the correct class, the handoff and the absence of invented prices (docs/09), and at the client by the share of requests that have a record in the CRM (docs/19).

## 1.2 Target users

| User | Need | Interaction with the system |
|---|---|---|
| Customer (lead) | A fast, relevant answer and a clear next step | Writes in Telegram or WhatsApp |
| Sales manager | Complete, prioritized lead cards; a handoff when a human is required | Works in the CRM (Bitrix24) |
| Operator (LeadUp agency) | Control of questions, rules and quality | Configures rules and reads metrics |

Pilot client: TOO «RUKUS» (Karaganda), a B2B supplier of technical thermal insulation (Rokaflex), Technonikol membranes and waterproofing, and XPS for installation and construction companies. The first candidate for the pilot, Altay Santeh Opt (plumbing and heating supplies), no longer takes part since December 2026 (section 11). The agent is adapted to the pilot through a configuration profile (categories, questions, classes, knowledge base); the engine does not change, so the same system can be set up for another business with a new profile.

## 1.3 Aim

Build and evaluate an LLM agent that qualifies leads from messengers and writes validated lead cards to a CRM, handing over to a human when needed.

## 1.4 Objectives

1. Collect evidence about the process and requirements from the client and domain experts.
2. Review the literature and existing systems; justify technology choices.
3. Specify requirements with acceptance criteria; design the architecture.
4. Implement the system: Telegram channel, agent core, CRM adapter (Bitrix24 and a mock CRM), human handoff.
5. Add the WhatsApp channel (Cloud API).
6. Evaluate the agent against baselines on at least 100 labeled dialogues and report the metrics.

## 1.5 Expected outcomes

- A working product: Telegram channel, Bitrix24 adapter, handoff, tools for the manager.
- An evaluation report with metrics compared with baselines.
- Documentation and a reproducible setup (this repository).

## 1.6 Project scope

| In scope | Out of scope (this release) | Stretch goals |
|---|---|---|
| Telegram and WhatsApp; text dialogues, Russian first, Kazakh supported; one reminder to a silent customer; one CRM adapter (Bitrix24); human handoff; files forwarded to the manager; evaluation | Instagram, TikTok, voice, reading of files and photos, building an own CRM, fine-tuning foundation models | Hints from a photo of the product |

In October Kazakh dialogues and reminders were stretch goals. Both were built in December and are now part of the scope.

The work goes in two iterations. The state is that of 25 December 2026:

| | Iteration 1 | Iteration 2 |
|---|---|---|
| Channel | Telegram bot: works | WhatsApp Business (Cloud API), with the manager still able to answer from the WhatsApp Business app: the adapter is tested with a fake server, a real number is missing |
| Dialogue | Russian and Kazakh; questions only for missing fields; one card per request; one reminder: done | Reminders inside the 24-hour messaging window of WhatsApp |
| CRM | Bitrix24 lead or deal created and updated during the dialogue, stage by the state of the dialogue; mock CRM for tests: done on a demo portal | Stages agreed with the client on his own portal |
| Handoff | On request, complaint, file or error; the agent stays silent after the handoff; manager commands in Telegram: done | Silence also when the manager replies from the WhatsApp Business app |
| Reliability | Repeated deliveries of the same message are ignored; several clients on one server: done | Measured with several customers at once and with real traffic |
| Evaluation | Local models compared (E1, in progress), agent against B1 and B2 on the same dialogues, security probes: done on synthetic data | E2, E4, E5, real dialogues if the client agrees; A1, A2 and E3 are done |
| Demonstration | One lead in Telegram from the first message to the card in Bitrix24 | The same in WhatsApp |

## 1.7 Engineering complexity and realism of the scope

The engineering complexity lies in stateful dialogue management (an explicit state machine around the LLM), schema-constrained extraction with validation, writing to a CRM through an adapter with retries and without duplicates, guardrails against hallucination and prompt injection, asynchronous webhook processing and an evaluation harness with baselines. The scope is realistic for one student because the work goes in iterations: one pilot business, one CRM and one channel first (Telegram); the other channel and the remaining functions are separated as a later iteration or stretch goals. What goes beyond a minimum version is listed in docs/22.
