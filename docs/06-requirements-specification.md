# 6. Requirements specification

Priorities follow MoSCoW. The rules for the classes and the handoff were confirmed by a sales manager of RUKUS in the questionnaire of 14 December 2026 (7 of the 11 borderline cases, [docs/18](18-qualification-rules.md)). The client has not approved the complete list below in writing. Numeric thresholds are initial targets: they were written before the measurements and are not changed to fit a result.

FR-01 to FR-14 and NFR-01 to NFR-10 are the requirements of October 2026. FR-15 to FR-23 were added on 25 December 2026: the work on the pilot profile and the test dialogues had shown that they are needed, and the code already does them. The numbers of the old requirements did not change; every change of wording is listed in section 6.5.

## 6.1 Functional requirements

<!-- widths: 8,31,9,34,18 -->
| ID | Requirement | Priority | Acceptance criterion | Verification |
|---|---|---|---|---|
| FR-01 | Receive and send text messages through the Telegram Bot API | Must | A message to the test bot is stored with channel, chat id and timestamp; the bot replies within NFR-01 | Integration test |
| FR-02 | Receive and send messages through the WhatsApp Cloud API | Must (iteration 2) | Round trip with a test number; only allowed message types (templates outside the 24-hour window) | Integration test, manual |
| FR-03 | Keep per-lead dialogue state and history across restarts | Must | After a restart the next message continues the same state | Integration test |
| FR-04 | Run a qualification dialogue that asks only for missing fields | Must | A field already provided is asked again in at most 5% of 20 scripted scenarios | Scenario test |
| FR-05 | Extract data into a typed lead schema and validate it | Must | 100% of stored leads pass validation; invalid output is retried, then flagged for a human | Schema test |
| FR-06 | Classify the lead as HOT, WARM or COLD with a short rationale | Must | Accuracy of 0.80 or higher against labels made by the rules of docs/18; macro-F1 and agreement with human labels are reported | Evaluation |
| FR-07 | Create or update the lead in the CRM through an adapter | Must | One CRM lead or deal per request with fields, class and transcript; updated after every message until a manager takes it over; no duplicates on repeated runs | Integration test (mock CRM, Bitrix24 sandbox) |
| FR-08 | Hand over to a human on triggers (explicit request, complaint, low confidence, out of scope, repeated misunderstanding) | Must | The manager is notified; from then until the manager releases the chat, or the time set by the client passes without his answer (4 hours in the profile), the agent sends no automatic reply, with two exceptions: it thanks for a phone number that was missing in the card, and it answers the question "when will you answer?" once in the dialogue; handoff recall of 0.90 or higher | Scenario test, evaluation |
| FR-09 | Answer FAQ from a knowledge base without inventing prices or stock | Should | Unsupported-claim rate on the FAQ set of 2% or lower | Evaluation |
| FR-10 | Operator edits fields, rules and the knowledge base without code changes | Should | A configuration change takes effect after reload | Manual test |
| FR-11 | Log every agent decision and report metrics | Should | Each dialogue has a trace; a script prints the metrics | Inspection |
| FR-12 | Send a follow-up if the lead is silent | Could | One reminder after a configured delay, only if channel rules allow | Manual test |
| FR-13 | Forward a file or a photo from the customer to the manager (until 25 December: "Accept a photo as a hint") | Could | A photo or a document from Telegram reaches the manager together with the note; the agent does not read it; if the file could not be forwarded, the customer is told so | Scenario test |
| FR-14 | Instagram and TikTok channels | Won't (this release) | Documented as future work | None |

**Added on 25 December 2026.** The criteria below were written after the functions existed, so they describe what is checked, not a forecast.

<!-- widths: 8,31,9,34,18 -->
| ID | Requirement | Priority | Acceptance criterion | Verification |
|---|---|---|---|---|
| FR-15 | Let the customer correct or cancel the request | Must | 0 requests confirmed with an old value: a "yes" with new data ("Да, но нужно 200 м2") shows the card again. A cancellation before the confirmation closes the request, sets the class COLD and sends one note to the manager. A correction or a cancellation after the confirmation goes to the manager and opens no new request | Scenario test |
| FR-16 | Let the manager control the chat from Telegram | Must | The commands `/list`, `/chats`, `/chat`, `/r`, `/release`, `/stop`, `/continue`, `/close` and `/delete` do what docs/17 says. A code shorter than 8 characters is refused and nothing is sent to a customer. After `/r` the agent sends no automatic reply until `/release` or until the time of FR-08 passes, with the same two exceptions as in FR-08 | Scenario test |
| FR-17 | Delete the data of a customer on request | Must | After `/delete` from the customer, or from the manager when the customer has no other conversation, 0 rows with his name, phone and messages are left in the database of the agent, waiting notes included. The words "удалите мои данные" go to the manager. The record in Bitrix24 is not deleted by the agent | Integration test |
| FR-18 | Strict price list | Must | With `strict: true` and `model_prices: false` amounts are written only by code from the lines of the price list; 0 amounts in the words of the model reach the customer. A product outside the list gets no price; its request is collected for the manager | Unit and scenario test, probe set T3 |
| FR-19 | Simple deal card and a task in Bitrix24 | Should | On a portal prepared with `bitrix-setup` the class, the product, the amount, the city, the deadline and the missing data are in fields of the deal, the comment holds only the conversation. A ready request gets exactly 1 task with a time: 15 minutes after the request for HOT, 2 hours for the others. If this time falls outside the working hours (before the opening, after the closing or on a day off), it is 15 minutes after the next opening for every class. A field changed by a person is not overwritten | Integration test (fake portal), demo portal |
| FR-20 | Offer ready answers as buttons in Telegram | Could | The buttons belong to the question that is asked; an answer in free text works as before; without the setting `buttons` there are none | Scenario test |
| FR-21 | Answer quick messages together | Should | Text messages with pauses shorter than `JOIN_MESSAGES_S` (2.5 s in the example settings) get 1 answer that uses all of them; after a message that looks finished the pause is 40% of the value; the agent waits at most three times the value; files and other chats are not joined | Integration test |
| FR-22 | Keep the wishes of the customer in the card | Should | A wish ("звоните после шести", "два счёта") is in the field `wishes`, in the card shown to the customer, in the note and in the field "Просит" of the deal; "да, только не звоните" confirms the request; the text is erased together with the other personal data (NFR-04) | Scenario test |
| FR-23 | Understand Russian and Kazakh typed in Latin letters and Kazakh without its special letters | Should | A test dialogue in Latin letters reaches a confirmed card with the same fields as in Cyrillic; brand names, e-mail addresses and English sentences of the test list are changed in 0 cases | Unit and scenario test |

## 6.2 Non-functional requirements

<!-- widths: 9,18,10,43,20 -->
| ID | Area | Priority | Acceptance criterion | Verification |
|---|---|---|---|---|
| NFR-01 | Latency | Must | p95 first reply within 10 s (initial target). The criterion of October does not name the number of customers at once; it is checked with one customer at a time, and the time under load is reported separately (TC-30) | Test run |
| NFR-02 | Reliability | Must | No lost messages; no duplicate replies on replay | Fault test |
| NFR-03 | Secrets | Must | No secrets in the repository; only placeholder examples | Inspection |
| NFR-04 | Privacy | Must | Customer data is processed only on own servers and by the channel and CRM providers; evaluation data is anonymized; retention is configurable | Inspection, network check |
| NFR-05 | Safety | Must | The model has no tools: only code writes to the CRM and to the channels, and the adapter has no operation that deletes a record; zero successful injection probes | Inspection, probe set |
| NFR-06 | Language | Must / Should | Russian required; Kazakh and English should | Scenario test |
| NFR-07 | Cost | Should | Energy per dialogue (local model) and API cost per dialogue (reference model) are reported | Evaluation |
| NFR-08 | Maintainability | Should | Channel, LLM and CRM are replaceable through interfaces; at least 70% line coverage of core logic (initial target) | Coverage report |
| NFR-09 | Data locality | Must | No customer data is sent to external AI services; the hosted reference model is used only in the evaluation on synthetic data | Code inspection, configuration check |
| NFR-10 | Hardware | Should | The production setup runs on a single consumer GPU with at most 8 GB of memory (initial target) | Experiment E5 |

## 6.3 Lead schema

Extracted by the model and checked by code: `intent` (buy, price, availability, consultation, other), `product_category` (list of the client profile), `product_details`, `quantity`, `project_type` (apartment, house, commercial), `urgency` (today, this_week, planning), `fulfilment` (delivery, pickup), `city`, `budget`, `name`, `phone`, `company`. An empty value means "not known"; "уточнит менеджер" means that the customer did not answer or does not know.

Kept by code next to these fields: `deadline_text` (the deadline in the customer's words), `asks_terms` (invoice, contract, cancellation) and, since 25 December 2026, `wishes` (what the customer asks for besides the goods, up to 400 characters).

Computed by code: `qualification` (HOT, WARM, COLD), `missing_fields`, `summary`. The class proposed by the model is stored for comparison only. The `confidence` of the model does not change the class, but it is used for the handoff: a message with `confidence` below `min_confidence` (0.35), or marked as not understood by the model, that brings no new field counts as a misunderstanding; after `max_misunderstandings` (2) such messages in a row the chat is handed over. Both values are set in the client profile.

## 6.4 Verifiability

There are 19 mandatory requirements: the 15 of October (8 functional and 7 non-functional) and 4 added on 25 December (FR-15 to FR-18). Each of them has a named verification method and a criterion that can be checked; the test cases are in [docs/16](16-test-cases.md), the state of each requirement in [docs/27](27-traceability.md).

## 6.5 Change history

| Date | Requirement | Change | Reason |
|---|---|---|---|
| 25 December 2026 | FR-15 to FR-23 | Added | The need was found while working on the pilot profile and on the test dialogues; the functions existed in the code without a requirement |
| 25 December 2026 | FR-06, FR-08, FR-09 | The number of the target is written here. The values are the ones that docs/09 already had: 0.80, 0.90, 2% | "Is reported" cannot be passed or failed |
| 25 December 2026 | FR-08 | "Until released" became "until released or until the time set by the client passes" | The rule of the client profile (docs/18, section 18.4) |
| 25 December 2026, evening | FR-08, FR-16, FR-19 | Two exceptions from the silence after a handoff; the time of the task outside the working hours | A comparison with the code (`core/engine.py`, `core/notify.py`) showed that the criteria promised more than the code does |
| 25 December 2026 | FR-13 | The file is forwarded to the manager; it is not described in the card. The old wording was "The photo description is added to the lead card and marked unverified" | The agent does not read files; the manager of RUKUS agreed to look at them himself (docs/18, case 3) |
| 25 December 2026 | NFR-01 | The target is the same; a remark about the load was added | The load was measured for the first time |
| 25 December 2026 | NFR-05 | "Only whitelisted tools; no destructive CRM tools" was replaced | The model never got tools (docs/26) |
| 25 December 2026 | Section 6.3 | `confidence` is used for the handoff, not only stored; new field `wishes` | The text did not match the code |
| 27 December 2026 | NFR-02, NFR-03, NFR-05 | No new text. The limit of messages from one customer (`MAX_MESSAGES_PER_HOUR`) and the note about failed logins (DIP-53) belong to these requirements: the limit to NFR-02 and NFR-05, the note to NFR-03 | A check of the documents asked where the new functions belong |
