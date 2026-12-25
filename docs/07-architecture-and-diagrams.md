# 7. Architecture and diagrams

## 7.1 Architectural description

The system is a server-side agent that runs on own hardware. Telegram updates are received by long polling and WhatsApp messages by a webhook. The channel adapter normalizes a message and puts a job into a Redis queue, so the channel gets a fast reply even when the model is slow.

The worker removes a job from the queue only after the work is done. A message that was left unanswered after a crash is found again at the start and once a minute.

A worker loads the dialogue state and history from PostgreSQL. The prompt builder asks the retriever for the few most relevant knowledge-base chunks: the question is turned into a vector by a local embedding model (bge-m3) and searched in Qdrant. The prompt (qualification script, retrieved chunks, short history) goes to the LLM client, which calls a quantized open-weight model in Ollama. The model address and name are configuration values, so the model can run on the home server or on a separate GPU node.

The model proposes the next reply and the extracted fields as JSON that must follow the lead schema. Code, not the model, decides state transitions. Guardrails validate the JSON and the policy: no price that is not in the price list, no promise of stock, delivery date or quantity. With `price_list.model_prices: false` the model names no sums at all; price lines are written by code. The CRM adapter creates the lead or deal in Bitrix24 with the first useful message and updates it after every message. The manager is notified when a handoff trigger fires or the request is confirmed, even if Bitrix24 is down. As soon as the manager answers the customer or changes the card, the agent leaves the card alone. Every step is stored as a trace for the evaluation.

No customer data is sent to external AI services. The hosted reference model exists only in the offline evaluation harness and receives only synthetic dialogues.

Each diagram below is described by its purpose, main elements, the reason for the chosen design, alternatives, limitations and its link to the implementation, as required by the university guidelines (section 2, table 2.3).

## 7.2 System context diagram

![Figure 1. System context diagram](../diagrams/png/system-context.png)

Source: `diagrams/system-context.mmd`

- **Purpose:** shows the system boundary, users, external services and data flows.
- **Elements:** three human roles (customer, manager, operator); messengers; own infrastructure with the agent and the local LLM; Bitrix24; the hosted reference model.
- **Why:** the boundary makes clear that the LLM is inside own infrastructure. The only external parties that see customer data are the messenger and the CRM, which the business already uses.
- **Alternative:** a hosted LLM inside the data flow (rejected, section 5.1).
- **Limitations:** the messenger providers still see message content; this cannot be avoided and is outside the system.
- **Implementation:** `LLM_BASE_URL` in the configuration points to own hardware; the reference client is a separate module used only by the evaluation scripts.

## 7.3 Use case diagram

Source: `diagrams/use-case.mmd`

- **Purpose:** shows who uses the system and for what; the border of the system follows from it.
- **Actors:** *Lead* (a customer in the messenger), *Manager* (sales manager of the client), *Operator* (keeps the rules and the knowledge base).
- **Use cases:** the lead sends messages, answers the questions, asks about products and terms, asks for a person. The manager takes over a chat, reads and corrects the card. The operator changes fields, rules and the knowledge base and reads metrics and traces.
- **Relations:** every message includes the extraction of the lead data, and this includes the write to the CRM: the card exists before the dialogue ends. A request for a person triggers the handoff.
- **Why:** the lead has no menu and no commands to learn; everything is said in plain words. The manager works in Bitrix24 and in the same messenger, no new program is added.
- **Alternatives:** a web form (rejected: customers of the pilot client already write to a messenger); a separate cabinet for the manager (rejected: a second place to look at besides the CRM).
- **Limitations:** the diagram does not show the order of steps (see 7.6) and the technical administrator, whose tasks are in docs/12.
- **Link to the code:** message handling in `core/engine.py`; commands of the manager in `core/manager_commands.py`; operator commands in `cli.py`.

## 7.4 Component diagram

![Figure 3. Component diagram](../diagrams/png/component.png)

Source: `diagrams/component.mmd`

- **Purpose:** shows modules, storage and interfaces.
- **Elements:** channel adapters and normalizer; Redis queue; agent core (conversation manager, prompt builder, retriever, LLM client, guardrails, tool executor, handoff); local inference and data stores; CRM adapters; offline evaluation.
- **Why:** each external dependency (channel, LLM, CRM) is behind an interface, so it can be replaced and mocked in tests (NFR-08).
- **Alternatives:** an agent framework (LangGraph) or a low-code flow (n8n). Rejected because the state logic must be explicit and testable, and the guidelines do not accept mainly low-code solutions.
- **Limitations:** a single worker process is enough for one small business; scaling to many clients needs more workers and a shared lock on the conversation.
- **Implementation:** one Python package per block (`channels/`, `core/`, `retrieval/`, `llm/`, `crm/`, `eval/`).

## 7.5 Deployment diagram

![Figure 4. Deployment diagram](../diagrams/png/deployment.png)

Source: `diagrams/deployment.mmd`

- **Purpose:** shows nodes, environment, network and dependencies.
- **Elements:** home server with Docker services (API, worker, Telegram poller, Redis, PostgreSQL, Qdrant), Ollama with the working model and the embeddings, database backups; GPU node (gaming PC with RTX 3070) for comparison runs; external Telegram, Meta and Bitrix24; a rented GPU used only for experiments.
- **Why:** option H1 from section 5.4: everything that serves customers is on one machine that is always on.
- **Alternatives:** H2 (a 7–9B model on the gaming PC, which must then stay on), H3 (12 GB GPU in the home server), cloud VPS (rejected: customer data would leave own servers).
- **Limitations:** 4 GB of GPU memory allow one 4B model and one request at a time.
- **Implementation:** `agent/docker-compose.yml`; Ollama listens only on the local network and Tailscale; firewall rules allow no access from the internet.

## 7.6 Sequence diagram: qualification of an incoming message

![Figure 5. Sequence diagram](../diagrams/png/sequence-qualification.png)

Source: `diagrams/sequence-qualification.mmd`

- **Purpose:** shows the key and most risky scenario with exceptions, timeouts and retries.
- **Elements:** customer, Telegram, channel adapter, queue, worker, retriever, LLM, guardrails, CRM adapter, manager.
- **Why:** the risky points are a slow or failed LLM, invalid JSON, a CRM error and duplicate updates. Each has an explicit rule:
  - duplicate `update_id` is ignored;
  - LLM timeout (30 s by default), one retry, then a polite message and handoff;
  - invalid output: one retry with the validation error, then handoff;
  - CRM error: the manager is told about the customer at once; the sync is marked as failed and the card is sent again after 1, 2, 4 … 60 minutes. If the request did not need the manager yet, he is warned after the third failed attempt; the attempts go on. The dialogue is not lost.
- **Alternatives:** synchronous processing in the webhook (rejected: the webhook would time out while the model runs).
- **Limitations:** timeout and retry values are initial and are tuned after E5.
- **Implementation:** `worker.py`, `core/engine.py` and `llm/ollama.py` (timeout, retry), `core/crm_sync.py` (retries), `crm/bitrix24.py`, `channels/telegram.py` (dedup).

## 7.7 State diagram: dialogue life cycle

![Figure 6. State diagram](../diagrams/png/state-dialogue.png)

Source: `diagrams/state-dialogue.mmd`

- **Purpose:** shows states, events, allowed transitions and failures of a conversation.
- **States:** New, Collecting, Confirming, Handoff, Silent, Done, Closed.
- **Why:** the state machine lives in code, so the model cannot skip confirmation or write to the CRM too early [5], [20]. Every handoff trigger is a named event and can be counted in the evaluation (handoff recall).
- **Failures:** invalid output twice and an unavailable LLM both lead to Handoff, never to a stuck dialogue.
- **Alternatives:** let the model decide the next step (rejected, not testable); a fixed decision tree (this is baseline B1).
- **Cancelling:** "Отмените, уже купили" closes the conversation; the manager is told and the class becomes COLD.
- **After Done:** a request for a person or a complaint moves the chat to Handoff; when the manager gives it back it returns to Done.
- **Limitations:** a new request after Done starts a new conversation for the same contact; the 24 h and 72 h timers are configuration values and depend on channel rules (WhatsApp 24-hour window).
- **Implementation:** `core/state_machine.py` with a transition table; `conversation.state` and `state_version` in PostgreSQL.

## 7.8 ER diagram

![Figure 7. ER diagram](../diagrams/png/er.png)

Source: `diagrams/er.mmd`

- **Purpose:** shows entities, keys, relations and data integrity.
- **Entities:** CONTACT, CONVERSATION, MESSAGE, LEAD, HANDOFF, CRM_SYNC, MANAGER_NOTE, LLM_TRACE, KB_DOCUMENT.
- **Integrity rules:**
  - `(channel, external_chat_id)` is unique in CONTACT: one contact per chat;
  - `channel_message_id` is unique: repeated deliveries are stored once;
  - LEAD has a unique `conversation_id`: one lead card per conversation;
  - `state_version` is an optimistic lock: two workers cannot change the same conversation at once;
  - CRM_SYNC keeps the CRM id, so a repeated run updates the same Bitrix24 lead and does not create a duplicate;
  - `CRM_SYNC.fingerprint` is the state of the card after our last write. If Bitrix24 shows another state, a person has changed the card and the agent does not write to it any more;
  - `CRM_SYNC.note` and `next_try_at` keep the notification that must still reach the manager and the time of the next attempt; MANAGER_NOTE does the same for messages that could not be sent in Telegram.
- **Why:** LLM_TRACE stores the model name and digest, prompt version and retrieved chunk ids for every call; this makes every answer reproducible and gives the data for the evaluation.
- **Alternatives:** a document store (MongoDB); rejected because the relations and unique keys above are the main integrity guarantees.
- **Limitations:** vectors are stored in Qdrant, not in PostgreSQL; `retrieved_chunk_ids` refers to Qdrant points and is not a foreign key. Evaluation results are stored as files (JSONL) next to the code, not in the database.
- **Implementation:** Alembic migrations in `agent/migrations/`; schema version in LEAD for changes of the lead schema.

## 7.9 Data flow diagram

![Figure 8. Data flow diagram](../diagrams/png/data-flow.png)

Source: `diagrams/data-flow.mmd`

- **Purpose:** shows where personal data goes, branching and quality control.
- **Production flow:** message → normalization → retrieval → local LLM → validation → PostgreSQL → Bitrix24. Invalid output after retry goes to a manager.
- **Evaluation flow:** real dialogues are exported only with the client's consent, anonymized and checked by hand (set T1). Only the synthetic sets (D, T2–T4) may go to the hosted reference model.
- **Retention:** a scheduled job deletes old messages after `RETENTION_DAYS` and erases the name, the phone and the lead fields of customers without activity for `PERSONAL_DATA_DAYS` (NFR-04).
- **Limitations:** anonymization is rule-based plus a manual check; a missed name in T1 is possible, so T1 never leaves own servers.
- **Implementation:** `eval/datasets/`, retention job in `jobs/retention.py`. The export and anonymization of T1 is not written yet: there is no consent for real dialogues.

## 7.10 Activity diagram: knowledge-base update

![Figure 9. Knowledge-base update](../diagrams/png/kb-ingestion.png)

Source: `diagrams/kb-ingestion.mmd`

- **Purpose:** shows the pipeline that turns the client's price list and FAQ into searchable chunks, with quality checks.
- **Steps:** parse → validate (columns, prices, duplicates) → normalize → chunk (one product or one FAQ answer per chunk) → embed → write to a new collection → smoke test with fixed questions → switch alias.
- **Why:** prices change often. A bad upload must not break the agent, so the new version is built next to the old one and switched only after the test; the old version stays for rollback.
- **Alternatives:** update chunks in place (rejected: a broken file would damage the live knowledge base).
- **Limitations:** PDF price lists with complex tables are not supported in this release.
- **Implementation:** `retrieval/ingest.py`; Qdrant collection aliases.

## 7.11 Key design decisions

1. **Local model behind an interface.** `LLM_BASE_URL` and `MODEL_NAME` are configuration; the same client also talks to the reference API in the evaluation (NFR-08, NFR-09).
2. **Retrieval before generation.** Prices, stock and terms come only from retrieved chunks [4], [13]; few short chunks because long context is used poorly [16].
3. **Explicit state machine around the LLM.** The model suggests, code decides [5], [20].
4. **Schema-constrained output with validation.** The inference server enforces the JSON schema; code validates it again; invalid output is retried once, then handed to a human.
5. **Tool whitelist and untrusted input.** The model can only search the knowledge base, upsert a CRM lead and request a handoff; customer text never becomes an instruction [9], [18], [25].
6. **Rule-based steps where rules are enough.** Language detection, phone normalization and deduplication are done in code.
7. **Asynchronous processing and idempotency.** Queue between channel and agent; unique keys for contacts, messages, leads and CRM ids (NFR-01, NFR-02).
8. **Network isolation.** Ollama, Qdrant, Redis and PostgreSQL are not reachable from the internet; admin access only through Tailscale.

## 7.12 Alignment of requirements, components, data and scenarios

| Requirement | Component | Data | Scenario (use case) |
|---|---|---|---|
| FR-01, FR-02 | Telegram and WhatsApp adapters, normalizer, queue | MESSAGE | Send message |
| FR-03 | Conversation manager (state machine) | CONVERSATION | Send message |
| FR-04, FR-05 | Prompt builder, LLM client, guardrails | LEAD | Qualify and extract lead data |
| FR-06 | Guardrails and classification step | LEAD.qualification | Qualify and extract lead data |
| FR-07 | CRM adapter (Bitrix24, mock) | CRM_SYNC | Create or update CRM lead |
| FR-08 | Handoff service | HANDOFF | Request human; take over chat |
| FR-09 | Retriever, embedding model, Qdrant | KB_DOCUMENT, chunks | Send message |
| FR-10 | Configuration loader, ingestion pipeline | KB_DOCUMENT | Configure rules and knowledge base |
| FR-11 | Trace store, evaluation harness | LLM_TRACE | View metrics and traces |
| NFR-04, NFR-09 | Local inference, retention job, anonymizer | All customer data | All |

## 7.13 Domain and class diagram

![Figure 10. Domain and class diagram](../diagrams/png/domain.png)

Source: `diagrams/domain.mmd`

- **Purpose:** shows the entities of a lead conversation, the services that change them, and the interfaces that make the channel, the language model and the CRM replaceable.
- **Elements:**
  - *Domain:* `Contact`, `Conversation` with its `State`, `Message`, `Lead`, `Handoff`, `CrmSync`, `LlmTrace`, `ManagerNote`.
  - *Services:* `Engine` handles one message from start to end; `Rules` holds the business rules of the client profile; `CrmSyncService` writes the card and repeats failed writes; `ManagerNotifier` tells the manager and keeps unsent notes; `Retriever` searches the knowledge base.
  - *Interfaces:* `LLMClient`, `CRMAdapter`, `ChannelSender`, `Embedder` (Python `Protocol` classes).
  - *Adapters:* one class per external system, plus test versions (`ScriptedLLM`, `MockCRM`, `CollectingSender`).
- **Why this design:** the model has no reference to the domain objects. It returns text and fields to `Engine`; only code changes the state, computes the class (`Rules.classify`) and writes to the CRM. This makes the decisions testable without a model.
- **Constraints kept by the model:** one contact per channel and chat; one message per channel message id; at most one lead per conversation; at most one CRM record state per lead; `state_version` prevents two workers from changing one conversation; allowed state changes are listed in `core/state_machine.py`.
- **Alternatives:** (1) an agent framework where the model calls tools itself, rejected because the order of steps would not be fixed (ADR-02, ADR-09); (2) entities with their own methods instead of services, rejected because one message changes several entities in one transaction.
- **Limitations:** `Engine` is still the largest module (about 1,250 lines; the reading of the fields is separate in `core/card_fields.py`, the patterns in `core/phrases.py`) and holds most of the dialogue logic; splitting it is technical debt. `Lead.fields` is a JSON dictionary, so its structure is checked by the lead schema in code, not by the database. The diagram leaves out helper classes, the queue and the worker (see the component diagram). `KbDocument` has no relation to other entities and is shown only in the ER diagram.
- **Link to the code:** entities in `db/models.py`; services in `core/engine.py`, `core/rules.py`, `core/crm_sync.py`, `core/notify.py`, `retrieval/retriever.py`; interfaces in `llm/base.py`, `crm/base.py`, `channels/base.py`, `retrieval/embed.py`; objects are connected in `container.py`.
