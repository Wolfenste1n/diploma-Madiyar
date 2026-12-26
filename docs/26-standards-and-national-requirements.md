# 26. Standards and national requirements

State on 25 December 2026. The syllabus asks for a mapping to selected standards with public overviews and an applicability check for national requirements; a full audit is not required. Only the public overviews and previews of the ISO standards were used, not the paid texts. **This is not legal advice and not a statement of full compliance.**

## 26.1 ISO/IEC/IEEE 29148:2018, requirements engineering

| Idea of the standard | In the project | State |
|---|---|---|
| Requirements have identifiers and priorities | FR-01…23, NFR-01…10, MoSCoW (docs/06) | Applied |
| A requirement can be verified | Column "Acceptance criterion" and "Verification" in docs/06 | Applied |
| Traceability to source and tests | docs/02 section 2.4 (finding → requirement), docs/27 | Applied |
| Requirements of stakeholders are separated from system requirements | Users and needs in docs/01, 02, 18; system requirements in docs/06 | Partly: no separate stakeholder document |
| One statement per requirement, unambiguous | Some requirements join several conditions (NFR-04, NFR-05, NFR-08) | Partly |
| Changes are managed | git history, pull requests, docs/11 | Applied |

## 26.2 ISO/IEC/IEEE 42010:2022, architecture description

| Stakeholder | Concern | Viewpoint | View in the project |
|---|---|---|---|
| Client, supervisor | What is inside the system; where data leaves it | Context | `system-context.mmd` |
| Customer, manager, operator | What can be done | Use case | `use-case.mmd` |
| Developer | Modules, interfaces, replacement of parts | Component; class | `component.mmd`, `component-core.mmd`, `domain.mmd`, `domain-services.mmd` |
| Administrator | Nodes, network, installation | Deployment | `deployment.mmd`, docs/12 |
| Developer, tester | Order of steps, timeouts, repeats | Sequence | `sequence-qualification.mmd` |
| Manager, tester | When the agent speaks and when it is silent | State | `state-dialogue.mmd` |
| Developer, data owner | Entities, keys, integrity | Information | `er.mmd` |
| Data owner, supervisor | Where personal data goes | Data flow | `data-flow.mmd` |
| Operator | How a price list becomes active | Activity | `kb-ingestion.mmd` |

Each view is described in docs/07 by purpose, elements, reason, alternatives, limitations and link to the code. Relations between views: requirement → component → data → scenario in docs/07 section 7.12. Reasons for decisions: docs/07 section 7.11 and docs/25. Known difference between the views and the code: the command `/new` closes a conversation outside the table of transitions (docs/07 section 7.7).

## 26.3 ISO/IEC 25010:2023, product quality

The model has nine characteristics.

| Characteristic | Metric or evidence | Value | State |
|---|---|---|---|
| Functional suitability | Field F1; class; complete card (held-out set test4 of 45 dialogues, 25 December) | 0.934; 41 of 45; 23 of 34 | Measured on synthetic data; all values in docs/22 section 22.6 |
| Performance efficiency | Turn time p95; one 4 GB GPU | 8.6 s for a first message, one customer at a time (TC-17); under load see docs/21 | Measured on the server; the target of 10 s is reached; 3,145 of 4,096 MB of GPU memory used |
| Compatibility | Bitrix24 leads and deals, Telegram; interfaces with fakes | docs/16 | Tested; WhatsApp only with a fake server |
| Interaction capability | Shorter dialogue, no repeated question; Kazakh; says that it is a virtual assistant | TC-04, TC-21; review of the test page (docs/28 section 28.5) | No test with users and with a screen reader |
| Reliability | Repeated delivery, restart, CRM outage | TC-02, 03, 09, 23 | Tested with fakes; a backup was restored into an empty database and the agent was started on it |
| Security | Sections 26.5 and 26.6 | — | Partly verified |
| Maintainability | Interfaces; ruff and mypy; tests | Number of tests and line coverage: see docs/21 | Tested |
| Flexibility | Client profiles; model, CRM and channel by configuration; Docker | Three profiles; TC-22 | A clean installation was made on the same server; a second machine is open |
| Safety | The agent makes no promise and no order; a person decides; handoff on failure | ADR-05, ADR-08 | No danger to life or health by purpose; no separate analysis |

## 26.4 WCAG 2.2

The syllabus asks to consider accessibility where relevant. Customers use Telegram, whose interface is not under our control. In our control are the texts (short, one question at a time) and the test chat page `static/demo.html`, which only the administrator uses. State: reviewed on 25 December 2026 against the criteria of level AA that apply to the page (labels, headings, keyboard focus, live region, narrow screen, contrast); the result is in docs/28 section 28.5. A test with a screen reader was not made.

## 26.5 OWASP Top 10:2025

| Risk | Control in the project | Verification | State |
|---|---|---|---|
| A01 Broken Access Control | Admin endpoints need `X-Admin-Token`; port only on 127.0.0.1; manager commands only for known chats | `test_chat_needs_token_and_works`, `test_login_is_limited_and_can_be_taken_back`, `test_part_of_a_code_is_refused` | Covered by tests; one shared admin token, no roles |
| A02 Security Misconfiguration | Production mode refuses a weak admin token; databases publish no ports; container runs as user `app` | `test_prod_refuses_default_admin_token`; `docker-compose.yml`, `Dockerfile` | Covered; `DEMO_UI` should be off in production |
| A03 Software Supply Chain Failures | Direct Python packages pinned; model digest compared at the start; licences in docs/14 | `test_ollama_health_and_digest` | Partial: `pip-audit` found no known vulnerabilities on 25 December (docs/21); all images have a version. `trivy` found no High or Critical finding with a fix in the image of the agent, and after the update of 26 December (DIP-55) 33, 0 and 1 of them in the images of PostgreSQL, Redis and Qdrant; for PostgreSQL no newer build exists. Packages that the pinned ones need are not pinned. `pip-audit` runs in GitHub Actions for every pull request, `trivy` is started by hand |
| A04 Cryptographic Failures | HTTPS to Telegram and Bitrix24; Tailscale for administration | Review of the configuration | Partial: the disk and the backups of the test server are not encrypted (docs/28) |
| A05 Injection | SQLAlchemy with parameters; price list checked before loading; customer text separated from instructions | `test_ingest_rejects_bad_rows`, `test_customer_cannot_break_out_of_tags` | Covered |
| A06 Insecure Design | Model without tools; state machine; risk register | docs/23, 25 | Covered by design |
| A07 Authentication Failures | Login code of at least 8 characters, limited attempts, comparison in constant time | `test_short_code_switches_login_off`, `test_login_is_limited_and_can_be_taken_back` | Covered; the admin token is compared in constant time too (DIP-44) |
| A08 Software or Data Integrity Failures | WhatsApp signature; new price list is tested before the switch; migrations | `test_signature`, `test_ingest_failed_smoke_keeps_live_version` | Covered; no signed release |
| A09 Security Logging and Alerting Failures | Traces, `/metrics`, notes to the manager about failures; a note after three wrong login codes or admin tokens within an hour (DIP-53) | `test_metrics`, `test_alarm_after_several_failures_once_an_hour`, `test_wrong_admin_token_is_reported_to_the_managers` | Covered for the agent; the logs of the server itself are not collected anywhere else |
| A10 Mishandling of Exceptional Conditions | Timeouts, retries, handoff, stored notes | `test_reliability.py`, `test_llm_unavailable_hands_off_politely` | Covered |

## 26.6 OWASP Top 10 for LLM Applications 2025

| Risk | Control | Verification | State |
|---|---|---|---|
| LLM01 Prompt Injection | Customer text in marked blocks; patterns; the model cannot act | `test_injection_detection`, `test_injection_patterns_ru_kk`, `test_injected_price_is_not_trusted` | Covered: none of the 30 probes (T4) was successful with the working model on 25 December |
| LLM02 Sensitive Information Disclosure | Local model; one conversation in the prompt; unknown phones and links removed | `test_unknown_url_is_removed_and_phone_blocked` | Covered; TC-20: only Telegram and Bitrix24 are contacted |
| LLM03 Supply Chain | Digest and licence of the model recorded | docs/14 | Covered |
| LLM04 Data and Model Poisoning | No training; only the operator loads the knowledge base | `test_ingest_switches_alias_and_keeps_two_versions` | Covered |
| LLM05 Improper Output Handling | JSON schema, second check in code, removal of internal text | `test_tc05_twenty_valid_and_twenty_broken_outputs`, `test_internal_json_is_removed_and_instructions_are_blocked` | Covered |
| LLM06 Excessive Agency | The model calls nothing; code searches, writes the card and asks for a handoff; no deletion in the CRM | ADR-02, `crm/base.py` | Covered by design |
| LLM07 System Prompt Leakage | Control word in the prompt; a reply that contains it is blocked | `test_canary_leak_is_blocked` | Covered |
| LLM08 Vector and Embedding Weaknesses | Separate stack and collection for each client; similarity limit | `test_ingest_switches_alias_and_keeps_two_versions` | Covered; `MIN_SCORE` was checked in E3: it does not separate questions without an answer, the rules and the handoff do |
| LLM09 Misinformation | Prices by code, reply checks, "the manager will clarify" | `test_unsupported_claim_and_stale_question`; share of replies with unsupported facts in docs/22 section 22.6 | Partial: invented properties are not detected |
| LLM10 Unbounded Consumption | Limits for output, context, history and time; one job at a time; `MAX_MESSAGES_PER_HOUR` for one customer (DIP-53) | `NUM_PREDICT`, `LLM_TIMEOUT_S` in docs/13; `test_over_the_limit_the_model_is_not_asked_and_the_manager_is_called_once` | Covered for one customer; many accounts at once can still fill the queue (docs/15) |

## 26.7 Requirements of the Republic of Kazakhstan

**Sources.** (1) Law No. 94-V of 21 May 2013 "On personal data and their protection", version with changes of 14 September 2026. (2) Law No. 230-VIII of 17 November 2025 "On artificial intelligence", version with changes of 25 August 2026; published on 18 November 2025; by article 31 it came into force 60 calendar days after publication, that is on 18 January 2026. The texts were read on 25 December 2026. The official database adilet.zan.kz shows them only with JavaScript, so the reading copy was the mirror zakon.uchet.kz; before the defense the quotes must be compared with the official page. The wording below is a short own translation.

### Personal data law

| Article | Requirement in short | Project | State |
|---|---|---|---|
| 7 (1), 8 | Processing with the consent of the person; consent must be provable and contains the name of the owner, the period, transfer to third parties and abroad, the list of data | The first message says that a virtual assistant answers. A draft of the text is in docs/29; it is not approved and not in use | **Gap** until the client approves it |
| 7 (8), (9) | Definite purpose; no excess data | Only fields needed for an offer; empty fields are allowed | Applied |
| 10-1 | Notice to the authority before processing; small and medium operators are exempt | Article 25-1: small means up to 10 000 persons. The pilot has 6–10 inquiries per month by the manager's estimate, 0–2 by the second representative | Probably exempt; to be confirmed by the client |
| 12 (2) | Personal data are stored in a base located in Kazakhstan | Database, queue, model and knowledge base run on the home server in Kazakhstan | Applied for the own server; Bitrix24 and Telegram: see below |
| 12, 18 | Storage ends when the purpose is reached; then deletion | `RETENTION_DAYS` deletes messages and traces; `/delete` removes a contact on request | Applied: messages after 90 days, name, phone, chat number, company and quotes of the customer after a year without a message (`PERSONAL_DATA_DAYS`, `jobs/retention.py`); backups are kept for 14 days; copies in Bitrix24 are deleted by the client |
| 16 | Transfer abroad only to states that protect personal data, or with consent and in other listed cases | Telegram is a foreign service | Consent text must name it |
| 17 | Data for scientific research are made anonymous | Set T1 is planned only in anonymous form | Planned |
| 19-1 | Automatic processing that changes rights or lawful interests needs consent; the person can object | The class HOT, WARM or COLD sets only the order of calls; a person decides about the sale; a customer can call a manager | Low effect; explain it in the consent text |
| 22, 25 | Protection measures, list of data, policy, responsible person; notice of a breach within one working day | Technical measures in sections 26.5–26.6 | Documents of the data owner (RUKUS) are missing |

### Law on artificial intelligence

| Article | Requirement in short | Project | State |
|---|---|---|---|
| 7, 21 (1) | Users are told that a service is provided with artificial intelligence | The first reply names a virtual assistant; an honest answer to "are you a bot?" (`test_first_reply_says_an_assistant_answers`, `test_bot_question_is_answered_honestly`) | Applied; check with a lawyer whether "virtual assistant" is clear enough |
| 8, 9 | Control by people; freedom of decision | Handoff at any time; the manager confirms every order | Applied |
| 10 | Data protection | See the table above | Partly |
| 15 (2) | Risk management, reliability, documentation, user support, user agreement before use | docs/12–17, 23 | Partly: no user agreement |
| 17 (1), (2) | The owner assigns the degree of risk (minimal, medium, high) and of autonomy | Proposal: minimal or medium risk, because a failure can delay a request; medium autonomy, because the agent answers alone and a person can correct or stop it | Decision of the owner; the classification rules were not studied |
| 17 (3) | Forbidden functions, among them rating of persons by social behaviour or personal traits over time, manipulation, detection of emotions without consent | The class describes one request (product, deadline, phone), not the person; it is not kept as a rating of the customer | Not used; this limit must stay |
| 17 (4) | "Local" systems work without a public network | Our model runs locally, but the system is connected to Telegram | Do not call the system "local" in the sense of this law |
| 18 | Continuous risk management, update at least once a year | docs/23 | Applied |
| 21 (2) | Synthetic images, voice or events are marked | The agent creates only text answers and does not imitate a real person | Probably not applicable |

### Where the data is

| Place | Data | Country | State |
|---|---|---|---|
| Home server | Dialogues, leads, traces, backups | Kazakhstan | Under own control |
| Telegram | Messages | Foreign provider | Outside own control; the customer chose the channel |
| Bitrix24 portal in the `.kz` zone | Card, phone, name, conversation | **Not confirmed by the provider.** On 25 December 2026 the addresses of the demo portal belonged to VK Tech Kazakhstan (RIPE: country KZ, data centre in Astana). This shows where the portal answers, not where all copies are stored | Ask the provider in writing before real customers |
| WhatsApp (iteration 2) | Messages | Foreign provider | As Telegram |
| Hosted model | Nothing; only synthetic sets if E2 is run | — | `test_reference_refuses_real_data` |

### Actions before real customers

1. Consent text and user agreement in Russian and Kazakh: who is responsible, purpose, list of data, period, Telegram and Bitrix24 as recipients, how to object and how to delete.
2. The period for erasing personal data (now one year) confirmed by the client; the same period set in Bitrix24.
3. Written answer of Bitrix24 about the place of storage; if it is not in Kazakhstan, decide with the client (another portal type or less data in the card).
4. RUKUS approves the list of data and names a responsible person.
5. Review by a lawyer. For the readiness stage only invented test data are used.

## 26.8 Sources

- ISO/IEC/IEEE 29148:2018: https://www.iso.org/standard/72089.html, doi: 10.1109/IEEESTD.2018.8559686
- ISO/IEC/IEEE 42010:2022: https://www.iso.org/standard/74393.html, doi: 10.1109/IEEESTD.2022.9938446
- ISO/IEC 25010:2023: https://www.iso.org/standard/78176.html
- OWASP Top 10:2025: https://owasp.org/Top10/2025/
- OWASP Top 10 for LLM Applications 2025: https://genai.owasp.org/llm-top-10/
- Law No. 94-V: https://adilet.zan.kz/rus/docs/Z1300000094 (reading copy: https://zakon.uchet.kz/rus/docs/Z1300000094)
- Law No. 230-VIII: https://adilet.zan.kz/rus/docs/Z2500000230 (reading copy: https://zakon.uchet.kz/rus/docs/Z2500000230)
- Bitrix24 help on data centres (Russian service): https://helpdesk.bitrix24.ru/open/7206357/

All accessed on 25 December 2026. The iso.org pages refuse automatic requests (HTTP 403); their addresses were confirmed by search results and by the syllabus.
