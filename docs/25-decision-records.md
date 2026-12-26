# 25. Architecture decision records

Format: context, decision, alternatives, consequences, evidence. "Date" is the first date that the repository or the tracker shows for the decision. State on 25 December 2026. Reference numbers in square brackets are from docs/references.md.

| ID | Decision | Date | Status |
|---|---|---|---|
| ADR-01 | The language model runs on own hardware | 8 Dec 2026 | Accepted |
| ADR-02 | Own state machine around the model | 24 Oct 2026 | Accepted |
| ADR-03 | `qwen3.5:4b` replaces `qwen2.5:3b` | 23 Dec 2026 | Accepted, to be confirmed by E1 |
| ADR-04 | Redis queue, a job is confirmed after the work | 12 Dec 2026 | Accepted |
| ADR-05 | Retrieval for facts, prices only by code | 16 Dec 2026, sums by the model switched off 24 Dec | Accepted |
| ADR-06 | Telegram by long polling | 8 Dec 2026 | Accepted for Telegram |
| ADR-07 | The CRM card belongs to the manager after his first change (fingerprint) | 23 Dec 2026 | Accepted |
| ADR-08 | Every failure ends with a manager | 24 Oct 2026, extended 24 Dec | Accepted |
| ADR-09 | No agent framework and no low-code platform | 24 Oct 2026 | Accepted |
| ADR-10 | Fields are checked by rules against the customer's words | 11 Dec 2026 | Accepted |

## ADR-01. The language model runs on own hardware

- **Context.** Conversations contain names, phones and cities. The guidelines forbid sending personal data to external services that are not approved. A committee must be able to repeat the results.
- **Decision.** An open-weight model in Ollama on the home server. A hosted model may be used only in the evaluation and only on synthetic data.
- **Alternatives.** Hosted API: better answers and no GPU, but data leaves the server and the provider may change the model. Rented server with a GPU: monthly cost and data outside own hardware.
- **Consequences.** (+) Data control, fixed model version, no price per request. (−) Only about 4B parameters fit into 4 GB; one request at a time; the student maintains the server; without power the agent is off.
- **Evidence.** docs/05 section 5.1; NFR-04, NFR-09; `llm/ollama.py`; `test_reference_refuses_real_data`. The comparison with a hosted model (E2) has not been run, so the loss of quality is not known.

## ADR-02. Own state machine around the model

- **Context.** The conversation has few clear stages. Language models are weak at tracking the state of a dialogue on their own [5].
- **Decision.** Seven states and a table of 22 allowed transitions in code. The model proposes text and fields; code decides the next state.
- **Alternatives.** The model decides the next step: flexible, but it can skip the confirmation and cannot be tested fully. Fixed decision tree: testable, but does not understand free text (this is baseline B1).
- **Consequences.** (+) An event that is not allowed in a state is an error; every handoff has a reason that can be counted. (−) Each new situation needs code and tests; `engine.py` has grown large. One change goes past the table: `/new` closes the open conversation directly, from any open state, because the customer has asked for a clean start (docs/07, section 7.7).
- **Evidence.** `core/state_machine.py`; `test_happy_path_transitions`, `test_cannot_confirm_while_collecting`; docs/07 section 7.7.

## ADR-03. `qwen3.5:4b` replaces `qwen2.5:3b`

- **Context.** The prototype used `qwen2.5:3b`. Its Qwen Research License does not allow commercial use, so it fails criterion 1 of docs/05 section 5.3.
- **Decision.** Use `qwen3.5:4b` (Apache-2.0), 4-bit, 8k context, all layers on the GPU, reasoning mode off, digest fixed.
- **Alternatives.** Keep `qwen2.5:3b`: faster (p50 8.8 s against 10.3 s) but not allowed for the pilot. `qwen3:4b`: Apache-2.0, but reached confirmation less often (0.538 against 0.769) and was slower. `gemma3:4b`: other licence terms; on 13 December it handed over without a reason more often than `qwen2.5:3b`.
- **Consequences.** (+) Licence allows a commercial pilot; larger context. (−) Results before 23 December describe another model and cannot be mixed with new ones.
- **Evidence.** docs/05 section 5.3 (16 development dialogues, equal field F1 of 0.929); `agent/docs/EVALUATION.md`; docs/14 section 14.2. On 16–18 dialogues neither model is proven better; the reason for the choice is the licence.

## ADR-04. Redis queue, a job is confirmed after the work

- **Context.** One answer takes several seconds. Telegram may deliver an update twice, and the process may stop in the middle of an answer.
- **Decision.** The channel stores the message and puts a job into Redis. The worker removes the job only after the answer is sent and stored. A lock per conversation keeps the order. Unanswered messages are found again at the start and once a minute.
- **Alternatives.** Answer inside the webhook: simple, but the channel waits and repeats the request. Remove the job when it is taken: a crash loses the message. RabbitMQ or Kafka: more guarantees, too heavy for one worker. A table in PostgreSQL as the queue: one service less, possible later.
- **Consequences.** (+) A crash does not lose a request. (−) A job may run twice, so every step must be safe to repeat: unique message id, one lead per conversation, saved CRM id. A crash between sending and storing can repeat one reply.
- **Evidence.** `queue.py`, `worker.py`; `test_redis_queue_ack_and_recover`, `test_stopped_worker_leaves_the_job_for_the_next_start`, `test_message_stored_while_the_queue_was_down_is_answered_later`, `test_duplicate_delivery_and_reprocessing`.

## ADR-05. Retrieval for facts, prices only by code

- **Context.** An invented price is the most harmful error (docs/23, RK-01). Models use long contexts poorly [16], so the whole catalogue in the prompt is not a solution.
- **Decision.** Questions are answered with a few retrieved fragments and prepared answers of the profile. In the mode of the pilot (`model_prices: false`) the model may not name any sum; code writes the price lines from the price list. A reply with an unknown price, percentage, phone or promise is replaced as a whole by a fixed text, for example "the manager will clarify".
- **Alternatives.** The model names prices from the retrieved text and code checks them: this was the first version and is still available for other clients. Fine-tuning on the price list: must be repeated after every price change.
- **Consequences.** (+) A price in a reply comes from the list. (−) The automatic check does not see an invented property without a number (docs/15). More text rules in the client profile.
- **Evidence.** `core/rules.py` (`price_answer`), `core/guardrails.py`; `test_model_may_not_name_prices_or_promise`, `test_invented_price_is_replaced`, `test_price_question_gets_price_lines_and_next_question`; the automatic check found no reply with an unsupported price or promise on the held-out sets (docs/22, section 22.6).

## ADR-06. Telegram by long polling

- **Context.** The home server has no public address of its own, and open ports on the router are not wanted.
- **Decision.** The bot asks Telegram for updates (`getUpdates`). The offset is saved; a repeated message is recognised by its own id, not by the offset. A webhook is used only for WhatsApp, which requires it, through a tunnel.
- **Alternatives.** Telegram webhook through a tunnel: lower delay, but one more public entry point and dependency. Port forwarding: exposes the home network.
- **Consequences.** (+) No incoming connection from the internet for Telegram. (−) Only one poller per bot; updates wait at Telegram for up to 24 hours, later ones are lost.
- **Evidence.** `channels/telegram.py` (`TelegramPoller`); `test_poller_moves_offset_and_persists`, `test_outage_waits_and_a_bad_update_is_skipped_after_a_few_attempts`; docs/05 section 5.2.

## ADR-07. The CRM card belongs to the manager after his first change

- **Context.** The card is updated after every message. If a manager corrects it, the next update could erase his work.
- **Decision.** After each write the agent stores a fingerprint of the card. Before the next write it reads the card. If the fingerprint is different, or the manager has answered the customer, the agent sets the status `manager` and never writes to this card again.
- **Alternatives.** Write only once at the end: no conflict, but an abandoned dialogue leaves no card. Write only separate agent fields: needs custom fields in each portal. Last writer wins: loses the manager's work.
- **Consequences.** (+) A manager can correct anything. (−) One more read before each write; later data from the customer reach the manager as a note, not in the card; a portal that changes values itself must not look like a person.
- **Evidence.** `core/crm_sync.py`, `crm/bitrix24.py` (`_fingerprint`, `_check_not_taken`), migration `0002_crm_fingerprint`; `test_card_changed_by_a_person_is_left_alone`, `test_portal_that_rewrites_tags_does_not_look_like_a_person`, `test_crm_is_not_touched_after_the_manager_answers`.

## ADR-08. Every failure ends with a manager

- **Context.** For a small company a lost request costs more than a delayed answer. The model, the CRM and the channel can fail.
- **Decision.** Invalid output after one repeat, an unavailable model, a complaint, a request for a person, a file or a repeated misunderstanding move the chat to `Handoff`; the full list of reasons is in docs/07, section 7.7. With the profile setting `model_needs_human: soft` a single unknown question goes to the manager as a note and the dialogue continues. The manager gets a note even when the CRM is down; the note stays in the database until it is delivered.
- **Alternatives.** Repeat without end: the customer waits. Tell the customer "error" and stop: the request is lost.
- **Consequences.** (+) A person knows about each problem. (−) More notes for the manager; the quality of handoff must be measured (recall 12 of 17 on the three held-out sets together, the target of 0.90 is not reached; docs/22, section 22.6).
- **Evidence.** `core/engine.py` (`_handoff`), `core/notify.py`, table `manager_note`; `test_invalid_output_twice_hands_off`, `test_llm_unavailable_hands_off_politely`, `test_manager_is_told_while_the_crm_is_down`, `test_note_is_kept_until_telegram_answers`.

## ADR-09. No agent framework and no low-code platform

- **Context.** Frameworks such as LangGraph and platforms such as n8n offer ready flows. The guidelines (section 4.1) do not accept projects made mainly with low-code tools.
- **Decision.** Plain Python with small interfaces: `LLMClient`, `CRMAdapter`, `ChannelSender`, `Embedder`, `JobQueue`.
- **Alternatives.** LangGraph: ready graph and storage of state, but one more dependency with its own concepts for seven states. n8n or Make: fast start, weak testing and versioning.
- **Consequences.** (+) Each part can be tested with fakes; few dependencies. (−) Retries, storage of state and traces are own code that must be maintained.
- **Evidence.** `container.py`; `agent/requirements.txt`; docs/05 section 5.2; docs/07 section 7.4.

## ADR-10. Fields are checked by rules against the customer's words

- **Context.** Small models fill empty fields by guessing: a deadline, a number, a phone (observed in the first runs, `agent/docs/PROTOTYPE_NOTES.md`).
- **Decision.** A value is stored only if the customer wrote it: digits of the phone, words for the deadline, numbers and units. Simple fields (phone, city, deadline, amount) are also found by code. The class is computed by rules; the class proposed by the model is kept only for comparison.
- **Alternatives.** Trust the model: more filled fields, but wrong ones. A second model call as a check: about twice the time on this hardware. Rules only: no description of the product (0 of 16 complete cards without the model).
- **Consequences.** (+) Fewer false values; the class can be explained. (−) Lists of words must be kept for Russian and Kazakh; an unusual phrase may be missed. A large part of the field F1 comes from the rules: 0.808 without the model against 0.907 with it.
- **Evidence.** `core/rules.py` (`grounded`, `cue_value`, `classify`); `test_grounding_of_extracted_fields`, `test_engine_drops_guessed_fields`, `test_model_cannot_invent_phone_or_name`; ablation "agent without the model" in EVALUATION.md.

## 25.1 Riskiest component and its proof of concept

**Which part.** The riskiest part was the language model on a graphics card with 4 GB: could a model of 3–4 billion parameters take the fields of a request from free Russian and Kazakh text without inventing prices, phones and deadlines, and answer within seconds? If not, the aim could not be reached on own hardware (ADR-01). The other parts (Telegram, the queue, the database, Bitrix24) are known techniques. Invented statements are the first risk in docs/23 (RK-01), the reply time is RK-08.

**What was tried, in this order.**

| Date | Check | What it showed |
|---|---|---|
| Beginning of December | The whole path with a real Ollama and the smallest model, `qwen2.5:1.5b`, on the CPU (`agent/docs/PROTOTYPE_NOTES.md`) | The path works. The model alone does not: it filled fields at random, invented phones and changed amounts |
| 12–13 December | `qwen2.5:3b` on the GTX 1650 Super, 30 held-out dialogues, against B1 and B2 (`agent/docs/EVALUATION.md`) | Median 8.2 s per turn, 5 of 12 complete cards; too few to prove an advantage |
| 21 December | Three models on 16 development dialogues | Equal field F1 for the two best; the class by rules was more accurate than the class of the model in all three |
| 25 December | `qwen3.5:4b`, 45 held-out dialogues (test4) | 23 of 34 complete cards against 6 for one prompt with the same model, p < 0.001; 3,145 of 4,096 MB of memory; p95 of the first reply 10.1 s, since 26 December 8.6 s (DIP-52) |

**What it decided.** The model only writes text and proposes fields; the state (ADR-02), the check of the fields against the customer's words (ADR-10) and the prices (ADR-05) belong to code. The idea is feasible on this card for one customer at a time. **What it did not settle:** several customers at once (p95 24 s with three, TC-30), wrong statements that are not prices, real dialogues.

This summary was written on 25 December from the records above. The first check was made on a prototype that existed before the code came into the repository on 11 December; no separate task or plan for a proof of concept was kept.
