# 7. Architecture and diagrams

## 7.1 Architectural description

The system is a server-side agent that runs on own hardware. Telegram updates are received by long polling and WhatsApp messages by a webhook. The channel adapter turns an update into one common message format. The intake stores the message in PostgreSQL and puts a job into a Redis queue, so the channel gets a fast reply even when the model is slow.

The worker removes a job from the queue only after the work is done. A message that was left unanswered after a crash is found again at the start and once a minute.

A worker locks the conversation, joins short messages sent one after another, and loads the dialogue state and history from PostgreSQL. A complaint or a file goes to the manager at once, without a call of the model. For any other message the engine searches the knowledge base: the question is turned into a vector by a local embedding model (bge-m3) and compared with the chunks in Qdrant. When the profile allows it, a plain value (a phone, a city, a date, an amount) is read by code. In all other cases the prompt (qualification rules, known fields, retrieved chunks, short history) goes to the LLM client, which calls a quantized open-weight model in Ollama. The model address and name are configuration values, so the model can run on the home server or on another computer in the network.

The model proposes the next reply and the extracted fields as JSON that must follow the lead schema. Code, not the model, decides state transitions. Code checks the JSON, drops values the customer did not write, and checks the reply: no price that is not in the price list, no promise of stock, delivery date or quantity. With `price_list.model_prices: false` the model names no sums at all; price lines are written by code. The CRM adapter creates the lead or deal in Bitrix24 as soon as the message is an inquiry (a product, a phone, or a wish to buy, to know a price or to get advice) and updates it after every message. The manager is notified when a handoff trigger fires or the request is confirmed, even if Bitrix24 is down. As soon as the manager answers the customer or changes the card, the agent leaves the card alone. Every call of the model is stored as a trace for the evaluation.

No customer data is sent to external AI services. A hosted reference model may be used only in the offline evaluation and only with synthetic dialogues; it has not been run yet.

Each diagram below is described by its purpose, elements and interactions, the reason for the chosen design, alternatives, limitations and its link to the implementation, as required by the university guidelines (section 2, table 2.3). The reasons are properties of the solution that can be checked in the code; the decisions with their dates are in [docs/25](25-decision-records.md). The sources of the diagrams are Mermaid files in `diagrams/`, the pictures are made from them.

| Figure | Diagram | Source |
|---|---|---|
| 1 | System context | `diagrams/system-context.mmd` |
| 2 | Use cases | `diagrams/use-case.mmd` |
| 3 | Components of the system | `diagrams/component.mmd` |
| 4 | Components of the dialogue core | `diagrams/component-core.mmd` |
| 5 | Deployment | `diagrams/deployment.mmd` |
| 6 | Sequence: one incoming message | `diagrams/sequence-qualification.mmd` |
| 7 | States of a dialogue | `diagrams/state-dialogue.mmd` |
| 8 | Entities and relations | `diagrams/er.mmd` |
| 9 | Data flow | `diagrams/data-flow.mmd` |
| 10 | Activity: knowledge-base update | `diagrams/kb-ingestion.mmd` |
| 11 | Domain classes | `diagrams/domain.mmd` |
| 12 | Services, interfaces and adapters | `diagrams/domain-services.mmd` |

Figures 13–15 are in [docs/08](08-ux-prototype.md).

## 7.2 System context diagram

![Figure 1. System context diagram](../diagrams/png/system-context.png)

*Figure 1. System context diagram.* Source: `diagrams/system-context.mmd`

- **Purpose:** shows the system boundary, users, external services and data flows.
- **Elements and interactions:** three human roles (customer, sales manager, operator); two messengers; the own home server with the agent and the local model; Bitrix24; the planned hosted reference model. A label "a / b" on an arrow names the data in both directions. The manager works in two places: he receives notes and files in Telegram and answers with commands there, and he works with the deal in Bitrix24. The agent writes the card, the task and the notification to Bitrix24 and reads the card back to see whether a person has changed it.
- **Why:** the language model is inside own infrastructure. The external parties that see customer data are the messenger and the CRM, which the business already uses.
- **Alternatives:** a hosted LLM inside the data flow: better answers and no own GPU, but conversations with names and phones would leave the server (section 5.1).
- **Limitations:** the messenger providers still see the message content; this is outside the system. WhatsApp is implemented and tested against a fake server only, there is no real number yet.
- **Link to the code:** `LLM_BASE_URL` in `config.py` points to own hardware; the client of the hosted model (`llm/reference.py`) is created only by the evaluation (`eval/run.py`), which refuses data sets that are not marked as synthetic.

## 7.3 Use case diagram

![Figure 2. Use case diagram](../diagrams/png/use-case.png)

*Figure 2. Use case diagram.* Source: `diagrams/use-case.mmd`

- **Purpose:** shows who uses the system and for what; the border of the system follows from it.
- **Actors:** *Customer* (a lead in the messenger), *Sales manager* (of the client), *Operator or administrator* (keeps the rules, the knowledge base and the server), *Bitrix24* as an external system.
- **Use cases and interactions:** the customer writes messages, answers the questions (also with a button), asks about products and terms, confirms, corrects or cancels the request, sends a file, asks for a person, stops or restarts the bot and deletes his data. The manager answers through the bot, returns, pauses or closes a chat, looks at chats and cards, and manages the list of managers. The operator changes rules, questions and buttons, loads the price list, reads metrics (`GET /metrics`) and traces (table `llm_trace`), installs the system, makes backups and runs the evaluation.
- **Relations:** every message includes the reading and the check of the lead data. The card is written only when the conversation is an inquiry: a product or a phone is named, or the customer wants to buy, to know a price or to get advice (`Engine._is_inquiry`); a greeting alone makes no card. A request for a person and a file include the handoff.
- **Exceptions:** the model fails or its output stays invalid: the chat is handed over; the CRM is down: the manager gets the note anyway and the card is written later; the customer cancels: the request is closed and the manager is told; the chat is with the manager: the agent is silent.
- **Why:** the customer needs no menu and no commands, everything can be said in plain words; the commands are an addition. The manager works in Bitrix24 and in the messenger he already has, no new program is added.
- **Alternatives:** a web form: the data are complete at once, but the customer must leave the messenger where he has started. A separate cabinet for the manager: more functions, but a second place to look at besides the CRM.
- **Limitations:** the diagram does not show the order of steps (see 7.6). The handoff of a file is a setting of the client profile (`attachment_handoff`); it is on in the profile of the pilot client.
- **Link to the code:** message handling in `core/engine.py`; commands in `core/customer_commands.py`, `core/manager_commands.py` and `core/manager_access.py`; operator commands in `cli.py`; metrics in `api.py`.

## 7.4 Component diagram

![Figure 3. Component diagram](../diagrams/png/component.png)

*Figure 3. Components of the system.* Source: `diagrams/component.mmd`

![Figure 4. Components of the dialogue core](../diagrams/png/component-core.png)

*Figure 4. Components of the dialogue core.* Source: `diagrams/component-core.mmd`

- **Purpose:** shows modules, services, storage, interfaces and protocols. Figure 3 gives the whole system, Figure 4 the parts that one dialogue turn uses.
- **Elements and interactions:**
  - *Entry points:* the Telegram process (long polling and commands), the HTTP API (WhatsApp webhook, test chat, manager actions, metrics) and the intake, which removes duplicates, stores the message and puts a job into the queue. `/chat` calls the engine directly, without the queue.
  - *Worker:* takes jobs, repeats failed ones, and runs periodic tasks: unanswered messages, failed CRM writes, waiting notes, reminders and retention.
  - *Dialogue core:* `engine.py` calls spelling, rules, search, prompt, model, schema check, field check, reply check and state machine in the order shown by the numbers in Figure 4. The rules are also asked again after the model has answered, for the class and the next question.
  - *Results for the manager:* the CRM sync writes the card and repeats failed writes; the notifier sends notes and files.
  - *Local inference and data:* Ollama for the model and the embeddings, Qdrant, PostgreSQL, Redis.
  - *Evaluation:* runs the same engine with its own database and synthetic dialogues.
- **Protocols:** HTTPS to Telegram, WhatsApp and Bitrix24; HTTP to Ollama and Qdrant; SQL to PostgreSQL; Redis list commands (`LPUSH`, `BLMOVE`, `LREM`) for the queue and `SET NX` for the lock.
- **Why:** each external dependency (channel, LLM, CRM, embeddings, queue) is behind an interface, so it can be replaced and mocked in tests (NFR-08). The model has no tools: it returns text and fields, and code does everything else.
- **Alternatives:** an agent framework (LangGraph): ready graph and storage of state, but one more dependency with its own concepts for seven states. A low-code flow (n8n): a fast start, but weak testing, and the guidelines do not accept mainly low-code solutions.
- **Limitations:** one worker process with one job at a time serves one small business. The lock on a conversation is already in Redis, so more workers are possible; on this hardware the limit is the graphics card, which answers one request at a time.
- **Link to the code:** one Python package per block (`channels/`, `core/`, `retrieval/`, `llm/`, `crm/`, `jobs/`, `db/`, `eval/`); the parts are connected in `container.py`.

## 7.5 Deployment diagram

![Figure 5. Deployment diagram](../diagrams/png/deployment.png)

*Figure 5. Deployment diagram.* Source: `diagrams/deployment.mmd`

- **Purpose:** shows nodes, environment, network and dependencies.
- **Elements and interactions:** one home server. In Docker Compose: `api`, `worker` and `telegram` (three processes of one image), `migrate` (creates the schema and stops), `postgres`, `redis`, `qdrant`, each with its own volume, and `tunnel` (cloudflared) for the WhatsApp webhook. `telegram` and `tunnel` are optional profiles. Ollama runs on the host and gets the graphics card directly. A cron task copies the database with `pg_dump` and keeps the copies for 14 days. The gaming PC and a rented GPU are planned for comparison runs; no run was made on them yet.
- **Network:** only `api` has a port on the server, and only on 127.0.0.1. PostgreSQL, Redis and Qdrant publish no ports. Telegram, Bitrix24 and the tunnel are reached by outgoing connections, so no port is open on the router. Replies to WhatsApp go from the worker to the Cloud API over HTTPS (not drawn). Ollama listens on port 11434 of the host; the setup script adds firewall rules that admit only the Docker networks and refuse other computers (they work when the firewall `ufw` is on). The administrator connects through Tailscale and SSH.
- **Why:** everything that serves customers is on one machine (option H1, section 5.4), and customer data stay there. The machine is planned for work around the clock.
- **Alternatives:** H2, a 7–9B model on the gaming PC: a larger model, but the PC must stay on. H3, a 12 GB card in the home server: a one-time cost. A rented cloud server: no own hardware, but customer data leave the own server.
- **Limitations:** 4 GB of GPU memory allow one 4B model and one request at a time. There is one server, and at present its owner switches it off by hand from time to time (docs/23, RK-10): when it is off, the agent does not answer; Telegram keeps the updates for up to 24 hours.
- **Link to the code:** `agent/docker-compose.yml`, `agent/deploy/server_setup.sh`, `agent/deploy/ollama-override.conf`, `agent/deploy/backup.sh`; one stack per client is created by `agent/deploy/new_client.sh`.

## 7.6 Sequence diagram: qualification of an incoming message

![Figure 6. Sequence diagram](../diagrams/png/sequence-qualification.png)

*Figure 6. Sequence diagram.* Source: `diagrams/sequence-qualification.mmd`

- **Purpose:** shows the key and most risky scenario with exceptions, timeouts and retries.
- **Elements and interactions:** customer, Telegram, the poller, PostgreSQL, the Redis queue, the worker with the engine, the retriever, the model, Bitrix24 and the manager. The reply is sent before the CRM is called, so the customer does not wait for Bitrix24. The note to the manager is sent after the attempt to write the card, also when this attempt has failed.
- **Why:** the risky points are a slow or failed LLM, invalid JSON, a CRM error and repeated updates. Each has an explicit rule:
  - a repeated message is found by the unique key (channel, chat id and message id) in PostgreSQL and ignored; `update_id` only moves the offset of the poller;
  - LLM timeout (30 s by default) or invalid output: one more attempt, then handoff (`llm_unavailable` or `invalid_output`; the profiles allow one such turn, `max_invalid_outputs: 1`). The customer gets a prepared text;
  - another message before the pause for quick messages is over (`JOIN_MESSAGES_S`): the model, which already works, is stopped, the transaction is rolled back and the turn starts again with the joined text; nothing is sent before the pause is over;
  - an unsupported price, percent, phone or promise in the reply: the whole reply is replaced by a fixed text;
  - CRM error: the note says that the card is not written yet; the card is sent again after 1, 2, 4 … 60 minutes. If the request did not need the manager yet, he is warned after the third failed attempt; the attempts go on;
  - the reply cannot be sent: two attempts, then a note to the manager;
  - an unexpected error in the worker: three attempts of the job, then a note to the manager with the text of the customer.
- **Alternatives:** synchronous processing in the webhook: fewer parts, but the webhook would wait while the model runs, and the channel would send the message again.
- **Limitations:** the diagram shows Telegram; WhatsApp comes through the webhook in `api.py` and then follows the same path. The reply is sent before the database commit: after a crash between the two steps the customer can get a second reply, but not a second card.
- **Link to the code:** `channels/telegram.py` (offset, message key), `core/service.py` (storage, duplicates, joining of quick messages), `worker.py` (lock, attempts), `core/engine.py` (turn), `llm/ollama.py` (timeout), `core/crm_sync.py` (order, repeats), `crm/bitrix24.py`, `core/notify.py`.

## 7.7 State diagram: dialogue life cycle

![Figure 7. State diagram](../diagrams/png/state-dialogue.png)

*Figure 7. State diagram.* Source: `diagrams/state-dialogue.mmd`

- **Purpose:** shows states, events, allowed transitions and failures of a conversation.
- **States:** *New* (nothing answered yet), *Collecting* (the agent asks for missing data), *Confirming* (the card is shown, "is everything correct?"), *Handoff* (a person answers), *Silent* (a reminder was sent), *Done* (the request is accepted), *Closed*.
- **Events and transitions:** the names on the arrows are the names in the code. The table has 22 transitions; an arrow with two events stands for two of them.

| Event | Meaning |
|---|---|
| `greeted`, `field_extracted`, `all_required_present` | Normal course of the dialogue |
| `confirmed`, `corrected`, `cancelled` | Answer of the customer to the card; a customer can also cancel earlier |
| `handoff` | One of the reasons below, or the manager writes to the customer first |
| `manager_released`, `back_to_done` | The chat is given back to the agent, by the manager or by time (`release_handoff_after_hours`); after an accepted request it returns to *Done* |
| `manager_closed` | The manager closes the chat; also used when the customer comes back after a long pause and a new conversation starts |
| `called_after_done` | A request for a person or a complaint after the request was accepted |
| `no_reply`, `customer_replied`, `followup_expired` | One reminder after 24 hours (22 in WhatsApp), closing at 72 hours |

- **Reasons of a handoff:** `customer_request`, `complaint`, `out_of_scope`, `attachment`, `off_list`, `urgent_unknown`, `no_answer`, `model_needs_human`, `misunderstanding`, `invalid_output`, `llm_unavailable`, `manager_reply`, `manager_in_app`. The reason is stored in the table HANDOFF and can be counted. Which reasons are used depends on the client profile: with `model_needs_human: soft` an unknown question, an invoice or a product outside the price list is passed to the manager as a note and the dialogue goes on. A low confidence of the model is not a reason by itself: it raises the counter of misunderstandings.
- **Failures:** invalid output and an unavailable LLM lead to *Handoff*, never to a stuck dialogue.
- **In Handoff** the agent is silent and passes each message to the manager. Two exceptions: it thanks for a phone number that was still missing, and it answers "when will you call?" once.
- **Without a change of the state:** an upset remark about an earlier order gets an apology and a note to the manager, and the request goes on; `/stop` and `/continue` switch the automatic replies off and on (`auto_reply`).
- **Why:** the state machine is in code, so the model cannot skip the confirmation or accept a request [5], [20]. An event that is not allowed in the current state is an error.
- **Alternatives:** let the model decide the next step: flexible, but it cannot be tested fully; a fixed decision tree: testable, but it does not understand free text (this is baseline B1).
- **Limitations:** `/new` closes the open conversation directly, outside the table, from any open state (`Engine.start_new`); so does the one-prompt baseline B2, which has no confirmation step. A new request after *Done* starts a new conversation for the same contact. The reminder times are configuration values; WhatsApp allows free text only within 24 hours after the last message of the customer.
- **Link to the code:** `core/state_machine.py` (table), `core/engine.py`, `jobs/followup.py`, `core/cards.py` (`REASON_LABELS`); `conversation.state` and `state_version` in PostgreSQL.

## 7.8 ER diagram

![Figure 8. ER diagram](../diagrams/png/er.png)

*Figure 8. ER diagram.* Source: `diagrams/er.mmd`. "null" means that the field may be empty, "unique pair" that the two marked fields are unique together, "cascade" and "set null" what happens when the parent row is deleted.

- **Purpose:** shows entities, keys, relations and data integrity.
- **Entities and relations:** a CONTACT has conversations; a CONVERSATION has messages, handoffs, traces and at most one LEAD; a LEAD has at most one CRM_SYNC. LLM_TRACE also points to the message that caused the call. MANAGER_NOTE and KB_DOCUMENT stand alone.
- **Main values:** `channel` is telegram, whatsapp or test; `message.kind` is text, contact, media, unsupported, joined, manager, manager_app, welcome, followup, limit or send_failed; `lead.qualification` is HOT, WARM or COLD by the rules, `llm_qualification` is the proposal of the model; `crm_sync.status` is pending, ok, failed or manager; `crm_sync.crm` is `mock` or `bitrix24:` with a short hash of the portal address, so a card number of an old portal is not used in a new one.
- **Integrity rules:**
  - `(channel, external_chat_id)` is unique in CONTACT: one contact per chat;
  - `(channel, channel_message_id)` is unique in MESSAGE: repeated deliveries are stored once;
  - LEAD has a unique `conversation_id`: one lead card per conversation;
  - `state_version` is an optimistic lock: when two processes change the same conversation, the second write fails and the job is repeated;
  - CRM_SYNC has a unique `lead_id` and keeps the CRM id, so a repeated run updates the same Bitrix24 card and does not create a duplicate;
  - `CRM_SYNC.fingerprint` is the state of the card after our last write. If Bitrix24 shows another state, a person has changed the card and the agent does not write to it any more;
  - `CRM_SYNC.note` and `next_try_at` keep the notification that must still reach the manager and the time of the next attempt; MANAGER_NOTE does the same for messages that could not be sent in Telegram or that wait for working hours.
- **Deletion:** deleting a contact deletes its conversations, messages, lead, CRM status, handoffs and traces (ON DELETE CASCADE); `llm_trace.message_id` becomes empty when only the message is deleted (SET NULL). The command `/delete` relies on this. Waiting notes about the customer have no foreign key and are deleted by the command itself.
- **Why:** LLM_TRACE stores the model name and digest, the prompt version, the raw output and the retrieved chunk ids of every call. This shows later which model and which facts stood behind an answer, and gives the data for `/metrics`.
- **Alternatives:** a document store (MongoDB): a flexible form of the card, but the relations, unique keys and cascades above would have to be kept by the application.
- **Limitations:** `LEAD.fields` is JSON, so its structure is checked in code (`core/lead_schema.py`), not by the database; besides the fields of the schema it holds a few service values, for example the deadline in the customer's own words, his wishes and terms. Vectors are stored in Qdrant; `retrieved_chunk_ids` refers to its documents and is not a foreign key. Evaluation results are stored as files, not in this database.
- **Link to the code:** `db/models.py`; Alembic migrations 0001–0003 in `agent/migrations/`; `lead.schema_version` marks changes of the lead schema.

## 7.9 Data flow diagram

![Figure 9. Data flow diagram](../diagrams/png/data-flow.png)

*Figure 9. Data flow diagram.* Source: `diagrams/data-flow.mmd`

- **Purpose:** shows where personal data goes, branching and quality control.
- **Elements and interactions, production:** the intake stores every message. A complaint or a file goes to the manager at once. For other messages the knowledge base is searched; a plain value is read by code, the rest goes to the local model. There are three controls: the JSON is checked (one repeat), values the customer did not write are dropped, and a reply with an unknown price or a promise is replaced by a fixed text.
- **Where personal data leave the server:** to the messenger of the customer (the reply), to Bitrix24 (name, phone, request, conversation) and to the manager's Telegram (name, phone, request, a copy of the file). The manager also gets such a note when a request starts, is ready or is cancelled, not only at a handoff.
- **Where they are stored:** CONTACT, MESSAGE and LEAD; also `llm_trace.raw_output` and MANAGER_NOTE, which can contain the words of the customer; and the daily copies of the database.
- **Evaluation:** separate database, synthetic sets (D, T2–T4). Dashed: a set of real dialogues T1 with consent, anonymized and checked by hand, and a hosted reference model that would see only synthetic data. Neither is done.
- **Retention:** a daily job deletes messages and traces of finished or abandoned conversations after `RETENTION_DAYS`. For customers without a message for `PERSONAL_DATA_DAYS` it erases the name, the phone and the chat number, and in the lead card also the company, the terms and the wishes, which quote the customer (NFR-04). `/delete` does this at once for one customer.
- **Why:** personal data leave the server only to the messenger, to Bitrix24 and to the manager's Telegram. The language model and the knowledge base work inside the server, so the text of a dialogue is not sent to an AI provider.
- **Alternatives:** notes without a name and a phone: less personal data in Telegram, but the manager would have to open the CRM to call back, and could not call while the CRM is down. Storing only the card without the messages: less data, but neither the history for the next turn nor the check of an answer would be possible.
- **Limitations:** a deletion does not reach copies made before it: backups are kept for 14 days, and the card in Bitrix24 and the notes in Telegram are deleted there by the client. Anonymization of T1 would be done by rules and by hand and could miss a name, so T1 would stay on the own server. The export and the anonymization are not written: there is no consent for real dialogues.
- **Link to the code:** `core/service.py`, `core/engine.py`, `core/guardrails.py`, `core/cards.py` (`manager_note`), `core/notify.py`, `crm/bitrix24.py`, `jobs/retention.py`, `core/customer_commands.py`, `agent/deploy/backup.sh`; data sets in `agent/eval/datasets/`.

## 7.10 Activity diagram: knowledge-base update

![Figure 10. Knowledge-base update](../diagrams/png/kb-ingestion.png)

*Figure 10. Knowledge-base update.* Source: `diagrams/kb-ingestion.mmd`

- **Purpose:** shows the pipeline that turns the client's price list and FAQ into searchable chunks, with quality checks.
- **Elements and interactions:** the operator puts `csv`, `xlsx` or `md` files into `kb/` and starts the load. Rows are read, header names, prices and stock are brought to one form, and the rows are checked: required columns, a price above 0, readable stock, no repeated product or article number. One error stops the load, and the report names the file and the line. An unknown category is only a warning, the product is saved as "other". Then one chunk per product or FAQ answer is embedded with bge-m3 and written to a new Qdrant collection.
- **Smoke test:** each question of `smoke.yaml` must find its expected text among the first `TOP_K` chunks. At least 80% must pass (`--min-pass-rate`). Without this file the first ten product names are used as questions. If the test fails, the new collection is deleted.
- **Switch:** the alias `kb_current` moves to the new collection; the two newest collections are kept, older ones are deleted, and a KB_DOCUMENT row with the checksum is saved for every file.
- **Why:** a bad upload cannot break the agent, because the new version is built next to the live one and becomes active only after the test.
- **Alternatives:** changing the chunks in place: simpler, but a broken file would damage the live knowledge base and the customer could get half of the new prices.
- **Limitations:** PDF price lists are not read. Currency is not converted, all prices are in tenge. The previous collection stays, but there is no command that switches back to it; the way back is to load the previous file again. A client with a strict price list has the prices in `qualification.yaml` (docs/17), because there code writes them.
- **Link to the code:** `retrieval/ingest.py`, `retrieval/store.py` (alias), `leadagent ingest` in `cli.py`, `POST /kb/reload` in `api.py`.

## 7.11 Key design decisions

1. **Local model behind an interface.** `LLM_BASE_URL` and `MODEL_NAME` are configuration; a second client for a hosted reference model has the same interface and is used only by the evaluation (NFR-08, NFR-09).
2. **Retrieval before generation.** Facts for free answers come from retrieved chunks [4], [13]; few short chunks, because long context is used poorly [16]. In the strict mode prices are written by code from the price list.
3. **Explicit state machine around the LLM.** The model suggests, code decides [5], [20].
4. **Schema-constrained output with validation.** The inference server enforces the JSON schema; code validates it again; invalid output is retried once, then handed to a human.
5. **The model has no tools.** It returns text and fields; code searches, writes the card and hands over. Customer text is marked as data and never becomes an instruction [9], [18], [25].
6. **Rule-based steps where rules are enough.** Language, spelling, phone, city, deadline, amount, the class of the lead and the removal of duplicates are done in code.
7. **Asynchronous processing and idempotency.** Queue between channel and agent; unique keys for contacts, messages, leads and CRM records (NFR-01, NFR-02).
8. **Network isolation.** Qdrant, Redis and PostgreSQL publish no ports, port 11434 of Ollama is closed for other computers by the firewall rules of `server_setup.sh`; admin access only through Tailscale.

## 7.12 Alignment of requirements, components, data and scenarios

| Requirement | Component | Data | Scenario (use case) |
|---|---|---|---|
| FR-01, FR-02 | Telegram and WhatsApp adapters, intake, queue | MESSAGE | Send a message |
| FR-03 | Engine and state machine | CONVERSATION | Send a message; confirm, correct or cancel |
| FR-04, FR-05 | Rules, prompt, LLM client, schema check, field check | LEAD | Read and check the data |
| FR-06 | Rules (`classify`) | LEAD.qualification | Read and check the data, set the class |
| FR-07 | CRM sync and CRM adapter (Bitrix24, mock) | CRM_SYNC | Write the lead card |
| FR-08 | Engine (handoff), notifier, manager commands | HANDOFF, MANAGER_NOTE | Ask for a person; hand over the chat; answer, release |
| FR-09 | Retriever, embedding model, Qdrant, reply check | KB_DOCUMENT, chunks | Ask about a product, price or terms |
| FR-10 | Client profile (`qualification.yaml`), ingestion pipeline | KB_DOCUMENT | Change rules; load the price list |
| FR-11 | Traces, `/metrics`, evaluation harness | LLM_TRACE | Read metrics and traces |
| FR-12 | Reminder job (`jobs/followup.py`) | CONVERSATION (`followup_sent_at`) | No actor: a periodic task of the worker |
| FR-13 | Notifier (`forward_file`) | MESSAGE (kind unsupported), HANDOFF | Send a file or photo |
| FR-15 | Rules (confirmation, cancellation), state machine | CONVERSATION, LEAD | Confirm, correct or cancel the request |
| FR-16 | Manager commands and access | CONVERSATION, HANDOFF | Answer through the bot; release, pause or close a chat; see chats |
| FR-17 | Customer and manager commands | CONTACT and all rows below it | Delete own data |
| FR-18 | Price list in Rules, reply check | `qualification.yaml` | Ask about a product, price or terms |
| FR-19 | Bitrix24 adapter, `bitrix-setup` | CRM_SYNC, deal in Bitrix24 | Write the lead card |
| FR-20 | Rules (`choices`), Telegram sender | `buttons` of the profile | Answer a question, also with a button |
| FR-21 | Intake (`join_quick_messages`), worker | MESSAGE (kind joined) | Send a message |
| FR-22 | Engine (wishes) | LEAD.fields | Read and check the data |
| FR-23 | Spelling | — (the message is stored as it was written) | Send a message |
| NFR-01, NFR-02 | Queue, worker, unique keys, retries | MESSAGE (`processed_at`), CRM_SYNC | All |
| NFR-04, NFR-09 | Local inference, retention job, `/delete`, anonymizer (planned) | All customer data | All |

FR-14 (Instagram and TikTok) is outside this release. The other non-functional requirements are properties of the whole system; their checks are in docs/27.

## 7.13 Domain and class diagrams

![Figure 11. Domain classes](../diagrams/png/domain.png)

*Figure 11. Domain classes.* Source: `diagrams/domain.mmd`

![Figure 12. Services, interfaces and adapters](../diagrams/png/domain-services.png)

*Figure 12. Services, interfaces and adapters.* Source: `diagrams/domain-services.mmd`. The arguments of the methods are shortened.

- **Purpose:** Figure 11 shows the entities of a lead conversation and their relations; Figure 12 shows the services that change them and the interfaces that make the channel, the language model, the queue and the CRM replaceable.
- **Elements and interactions:**
  - *Domain:* `Contact`, `Conversation` with its `State`, `Message`, `Lead`, `Handoff`, `CrmSync`, `LlmTrace`, `ManagerNote`; `LeadCard` is the form of a lead that is sent to the CRM.
  - *Services:* `Worker` takes jobs and calls `Engine`, which handles one message from start to end; `CardFields` is the part of the engine that reads and checks the fields; `Rules` holds the business rules of the client profile; `CrmSyncService` writes the card and repeats failed writes; `ManagerNotifier` tells the manager and keeps unsent notes; `Retriever` and `KnowledgeStore` search the knowledge base.
  - *Interfaces:* `JobQueue`, `LLMClient`, `CRMAdapter`, `ChannelSender`, `Embedder` (Python `Protocol` classes).
  - *Adapters:* one class per external system, plus versions for tests and single-process runs (`ScriptedLLM`, `MockCRM`, `CollectingSender`, `HashEmbedder`, `MemoryQueue`). `ReferenceClient` is for the evaluation only.
- **Why:** the model has no reference to the domain objects. It returns text and fields to `Engine`; only code changes the state, computes the class (`Rules.classify`) and writes to the CRM. This makes the decisions testable without a model.
- **Constraints kept by the model of the domain:** one contact per channel and chat; one message per channel message id; at most one lead per conversation; at most one CRM record state per lead; `state_version` prevents two workers from changing one conversation; allowed state changes are listed in `core/state_machine.py`.
- **Alternatives:** (1) an agent framework where the model calls tools itself: less own code, but the order of steps is not fixed (ADR-02, ADR-09); (2) entities with their own methods instead of services: closer to the classic object model, but one message changes several entities in one transaction, so a service would still be needed.
- **Limitations:** `Engine` is still the largest module (about 1,370 lines; the reading of the fields is separate in `core/card_fields.py`, the patterns in `core/phrases.py`, the correction of the spelling in `core/spelling.py`) and holds most of the dialogue logic; splitting it further is technical debt. `Lead.fields` is a JSON dictionary. The diagrams leave out helper classes and the dependency of `CrmSyncService` on `Rules` (labels of the card). `KbDocument` has no relation to other entities and is shown only in the ER diagram.
- **Link to the code:** entities in `db/models.py`; services in `worker.py`, `core/engine.py`, `core/card_fields.py`, `core/rules.py`, `core/crm_sync.py`, `core/notify.py`, `retrieval/retriever.py`, `retrieval/store.py`; interfaces in `queue.py`, `llm/base.py`, `crm/base.py`, `channels/base.py`, `retrieval/embed.py`; objects are connected in `container.py`.
