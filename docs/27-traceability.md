# 27. Traceability: requirement → component → test

State on 25 December 2026, branch of DIP-45. Requirements: docs/06. Test cases: docs/16. Automatic tests: `agent/tests/unit/`; every name in the table was found in the code by a search. The run of 24 December: 645 passed, 1 skipped (docs/16). The tests use a fake CRM, fake channels and prepared model answers.

**Status.** *Verified*: every part of the acceptance criterion is checked. *Partly verified*: implemented, but a named part is not checked. *Not verified*: no result yet. *Not implemented*: no code.

## 27.1 Functional requirements

Paths are relative to `agent/src/leadagent/`.

| Req. | Priority | Component | Test case | Automatic tests | Status |
|---|---|---|---|---|---|
| FR-01 Telegram | Must | `channels/telegram.py`, `core/service.py`, `queue.py`, `worker.py` | TC-01 | `test_parse_text_update`, `test_sender_payloads`, `test_poller_moves_offset_and_persists`, `test_worker_processes_queue` | Partly verified: reply time of the real bot not recorded |
| FR-02 WhatsApp | Must, iteration 2 | `channels/whatsapp.py`, `api.py` | TC-24 | `test_whatsapp_verify`, `test_whatsapp_webhook_enqueues_once`, `test_whatsapp_sender`, `test_service_window` | Partly verified: no real number |
| FR-03 State and history | Must | `core/state_machine.py`, `db/models.py` | TC-03 | `test_tc03_dialogue_continues_after_a_restart`, `test_happy_path_transitions`, `test_cannot_confirm_while_collecting` | Verified |
| FR-04 Only missing fields | Must | `core/engine.py`, `core/rules.py`, `core/prompt.py` | TC-04 | `test_tc04_city_from_the_first_message_is_never_asked`, `test_known_field_is_not_asked_again`, `test_same_question_is_asked_twice_at_most` | Verified on 25 December: 69 scripted dialogues with the working model, about 400 questions of the agent, none about a field that was already known (questions about a missing unit are not counted) |
| FR-05 Typed lead schema | Must | `core/lead_schema.py`, `core/guardrails.py` | TC-05, TC-06 | `test_tc05_twenty_valid_and_twenty_broken_outputs`, `test_tc06_invalid_output_leaves_no_invalid_lead`, `test_retry_fixes_invalid_output` | Verified |
| FR-06 HOT, WARM, COLD | Must | `core/rules.py`, `eval/` | TC-07 | `test_classification`, `test_hot_lead_when_urgent_with_phone`, `test_manager_rules_from_the_questionnaire` | Partly verified: 26 of 27 and 41 of 45 correct on synthetic data; labels of the manager are missing; "short rationale" is given as the summary, not as a separate field |
| FR-07 Lead in the CRM | Must | `core/crm_sync.py`, `crm/bitrix24.py`, `crm/mock.py` | TC-08, TC-09 | `test_tc08_second_run_updates_the_same_lead`, `test_tc09_pauses_grow`, `test_lost_answer_does_not_create_a_second_deal`, `test_card_changed_by_a_person_is_left_alone` | Verified by tests and on 25 December with a real demo portal (dialogue through the API of the working bot: deal, fields, stage, task) |
| FR-08 Handoff | Must | `core/engine.py`, `core/notify.py`, `core/manager_commands.py` | TC-10, TC-11 | `test_handoff_on_request_reads_the_message_first`, `test_two_misunderstandings_hand_off`, `test_llm_unavailable_hands_off_politely`, `test_tc11_agent_answers_again_after_release` | Verified in tests; recall 4 of 5 (test3) and 6 of 6 (test4) |
| FR-09 FAQ and prices | Should | `retrieval/`, `core/guardrails.py`, `core/rules.py` | TC-12, TC-13 | `test_invented_price_is_replaced`, `test_price_from_knowledge_base_is_kept`, `test_model_may_not_name_prices_or_promise` | Partly verified: prices are safe (0 of 144 and 0 of 257 replies on the held-out sets, 0 of 41 probes); by reading, 3 of 41 replies had a wrong statement that is not a price |
| FR-10 Configuration without code | Should | `core/rules.py`, `retrieval/ingest.py`, `profiles/` | TC-14, TC-15 | `test_tc14_tc15_price_list_update`, `test_kb_reload`, `test_ingest_failed_smoke_keeps_live_version`, `test_profiles_still_load` | Verified: TC-25 for the rules, TC-14 and TC-15 for the knowledge base; the service must be started again after a change of `qualification.yaml` |
| FR-11 Traces and metrics | Should | `db/models.py` (`LlmTrace`), `api.py`, `eval/metrics.py` | TC-16 | `test_tc16_trace_keeps_what_is_needed_to_repeat_the_answer`, `test_metrics`, `test_summarize_counts` | Verified: TC-16, digest in the traces of the working bot |
| FR-12 Reminder | Could | `jobs/followup.py` | **none in docs/16** | `test_followup_then_close`, `test_whatsapp_followup_respects_window`, `test_customer_answer_after_reminder_resumes` | Verified by automatic tests; add a test case |
| FR-13 Photo as a hint | Could | `core/notify.py` (`forward_file`) | none | `test_unsupported_media`, `test_specification_file_goes_to_manager_as_hot` | Not implemented as written: the file is forwarded to the manager, it is not described in the card |
| FR-14 Instagram, TikTok | Won't | — | none | — | Out of scope, docs/15 |

## 27.2 Non-functional requirements

| Req. | Priority | Component or measure | Test case | Automatic tests or evidence | Status |
|---|---|---|---|---|---|
| NFR-01 Latency | Must | `llm/ollama.py`, prompt cache | TC-17 | Turn p95 7.4 s on the held-out set; `test_prompt_starts_the_same_on_every_turn` | Verified on the server: median 6.3 s, p95 8.6 s for 50 first messages; delivery by Telegram not included |
| NFR-02 Reliability | Must | `queue.py`, `worker.py`, unique keys | TC-02 | `test_redelivered_message_is_ignored`, `test_duplicate_delivery_and_reprocessing`, `test_message_stored_while_the_queue_was_down_is_answered_later`, `test_lead_survives_crash_before_crm_call` | Verified in tests; messages older than 24 hours without power are lost (docs/15) |
| NFR-03 Secrets | Must | `.gitignore`, `.env.example` | TC-19 | `test_prod_refuses_default_admin_token` | Verified on 25 December: no secrets in 88 commits (docs/21) |
| NFR-04 Privacy | Must | `jobs/retention.py`, `/delete`, own server | **none in docs/16** | `test_retention_keeps_active_chats`, `test_delete_removes_the_name_and_the_phone`, `test_delete_removes_contact_and_history` | Verified by tests: messages by `RETENTION_DAYS`, name, phone and lead fields by `PERSONAL_DATA_DAYS`; the consent text is not approved (docs/29) |
| NFR-05 Safety | Must | `core/guardrails.py`, `core/prompt.py` | TC-18 | `test_injection_detection`, `test_canary_leak_is_blocked`, `test_customer_cannot_break_out_of_tags`, `test_injected_price_is_not_trusted` | Verified: 30 probes with the working model, none successful (TC-18) |
| NFR-06 Language | Must / Should | `core/textutil.py`, client profile | TC-21 | `test_detect_language`, `test_tc21_dialogue_in_kazakh`, `test_kazakh_dialogue_stays_in_kazakh`, `test_broken_kazakh_reply_is_replaced` | Partly verified: Kazakh quality not checked by a native speaker; English not tested |
| NFR-07 Cost | Should | — | **none** | Power of the graphics card read every second for 20 minutes of the evaluation run on 25 December: 38 dialogues, 74.5 W on average | Partly verified: 0.65 Wh per dialogue for the graphics card (the rest of the computer is not included); the API cost needs E2 |
| NFR-08 Maintainability | Should | Interfaces in `llm/base.py`, `crm/base.py`, `channels/base.py` | **none** | `test_same_dialogue_same_result_in_telegram_and_whatsapp`, `test_auto_mode_uses_deals_on_a_simple_portal` | Verified: line coverage 87% (target 70%) |
| NFR-09 Data locality | Must | `config.py`, `llm/reference.py` | TC-20 | `test_reference_refuses_real_data` | Verified: recorded connections of a complete dialogue (TC-20) |
| NFR-10 Hardware | Should | GTX 1650 Super 4 GB | **none** | Evaluation of 24 December ran on this GPU | Verified for the working model: 3,145 of 4,096 MB used with the desktop; experiment E5 not run |

## 27.3 Summary

| Status | Requirements | Number |
|---|---|---|
| Verified | FR-03, FR-04, FR-05, FR-07, FR-08, FR-10, FR-11, FR-12, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-08, NFR-09, NFR-10 | 16 |
| Partly verified | FR-01, FR-02, FR-06, FR-09, NFR-06, NFR-07 | 6 |
| Not verified | — | 0 |
| Not implemented or out of scope | FR-13, FR-14 | 2 |

Of the 15 mandatory requirements, 11 are verified and 4 partly (FR-01, FR-02, FR-06, NFR-06).

## 27.4 Test cases without a requirement and gaps to close

- TC-22 (clean installation) and TC-23 (restore) check the reproducibility demands of the guidelines, not a requirement of docs/06.
- Test cases to add to docs/16: reminder (FR-12), retention and deletion (NFR-04).
- Requirement to correct: FR-13, either describe the forwarding of files or keep it as future work.
- Order before the readiness assessment: FR-01 with the real bot.
