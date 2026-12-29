# 27. Traceability: requirement → component → test

State on 27 December 2026. Requirements: docs/06. Test cases: docs/16. Automatic tests: `agent/tests/unit/`; every name in the table was found in the code by a search. The run of 27 December: 1131 passed, 11 skipped (docs/16). The tests use a fake CRM, fake channels and prepared model answers.

**Status.** *Verified*: every part of the acceptance criterion is checked. *Partly verified*: implemented, but a named part is not checked. *Not verified*: no result yet. *Not implemented*: no code.

## 27.1 Functional requirements

Paths are relative to `agent/src/leadagent/`.

| Req. | Priority | Component | Test case | Automatic tests | Status |
|---|---|---|---|---|---|
| FR-01 Telegram | Must | `channels/telegram.py`, `core/service.py`, `queue.py`, `worker.py` | TC-01 | `test_parse_text_update`, `test_sender_payloads`, `test_poller_moves_offset_and_persists`, `test_worker_processes_queue` | Partly verified: reply time of the real bot not recorded |
| FR-02 WhatsApp | Must, iteration 2 | `channels/whatsapp.py`, `api.py` | TC-24 | `test_whatsapp_verify`, `test_whatsapp_webhook_enqueues_once`, `test_whatsapp_sender`, `test_service_window` | Partly verified: no real number |
| FR-03 State and history | Must | `core/state_machine.py`, `db/models.py` | TC-03 | `test_tc03_dialogue_continues_after_a_restart`, `test_happy_path_transitions`, `test_cannot_confirm_while_collecting` | Verified |
| FR-04 Only missing fields | Must | `core/engine.py`, `core/rules.py`, `core/prompt.py` | TC-04 | `test_tc04_city_from_the_first_message_is_never_asked`, `test_known_field_is_not_asked_again`, `test_same_question_is_asked_twice_at_most` | Verified on 25 December: 69 scripted dialogues with the working model, more than 350 questions of the agent, none about a field that was already known (questions about a missing unit are not counted) |
| FR-05 Typed lead schema | Must | `core/lead_schema.py`, `core/guardrails.py` | TC-05, TC-06 | `test_tc05_twenty_valid_and_twenty_broken_outputs`, `test_tc06_invalid_output_leaves_no_invalid_lead`, `test_retry_fixes_invalid_output` | Verified |
| FR-06 HOT, WARM, COLD | Must | `core/rules.py`, `eval/` | TC-07 | `test_classification`, `test_hot_lead_when_urgent_with_phone`, `test_manager_rules_from_the_questionnaire` | Partly verified: 26 of 27, 41 of 45 and 53 of 60 correct on synthetic data; labels of the manager are missing; "short rationale" is given as the summary, not as a separate field |
| FR-07 Lead in the CRM | Must | `core/crm_sync.py`, `crm/bitrix24.py`, `crm/mock.py` | TC-08, TC-09 | `test_tc08_second_run_updates_the_same_lead`, `test_tc09_pauses_grow`, `test_lost_answer_does_not_create_a_second_deal`, `test_card_changed_by_a_person_is_left_alone` | Verified by tests and on 25 December with a real demo portal (dialogue through the API of the working bot: deal, fields, stage, task) |
| FR-08 Handoff | Must | `core/engine.py`, `core/notify.py`, `core/manager_commands.py` | TC-10, TC-11 | `test_handoff_on_request_reads_the_message_first`, `test_two_misunderstandings_hand_off`, `test_llm_unavailable_hands_off_politely`, `test_tc11_agent_answers_again_after_release`, `test_phone_after_handoff_goes_into_the_card`, `test_when_will_they_call_is_answered_once_after_the_handoff` | Partly verified: the handoff and the silence are verified in tests; recall 4 of 5 (test3) and 6 of 6 (test4), 2 of 6 (test5), 17 of 30 (test6), 29 of 47 together, interval 0.47–0.74: the target of 0.90 is not reached |
| FR-09 FAQ and prices | Should | `retrieval/`, `core/guardrails.py`, `core/rules.py` | TC-12, TC-13 | `test_invented_price_is_replaced`, `test_price_from_knowledge_base_is_kept`, `test_model_may_not_name_prices_or_promise` | Partly verified: prices are safe (0 of 144, 0 of 257 and 0 of 310 replies on the held-out sets, 0 of 41 probes); by reading, at least 4 of 41 replies had a wrong statement that is not a price |
| FR-10 Configuration without code | Should | `core/rules.py`, `retrieval/ingest.py`, `profiles/` | TC-14, TC-15 | `test_tc14_tc15_price_list_update`, `test_kb_reload`, `test_ingest_failed_smoke_keeps_live_version`, `test_profiles_still_load` | Verified: TC-25 for the rules, TC-14 and TC-15 for the knowledge base; the service must be started again after a change of `qualification.yaml` |
| FR-11 Traces and metrics | Should | `db/models.py` (`LlmTrace`), `api.py`, `eval/metrics.py` | TC-16 | `test_tc16_trace_keeps_what_is_needed_to_repeat_the_answer`, `test_metrics`, `test_summarize_counts` | Verified: TC-16, digest in the traces of the working bot |
| FR-12 Reminder | Could | `jobs/followup.py` | TC-26 | `test_followup_then_close`, `test_whatsapp_followup_respects_window`, `test_customer_answer_after_reminder_resumes` | Verified by automatic tests with a moved clock |
| FR-13 Files and photos to the manager | Could | `core/notify.py` (`forward_file`) | TC-40 | `test_specification_file_goes_to_manager_as_hot`, `test_file_that_did_not_reach_the_manager_is_not_promised`, `test_unsupported_media` | Verified in tests for the new wording of 25 December; the photo hint of October was not built |
| FR-14 Instagram, TikTok | Won't | — | none | — | Out of scope, docs/15 |
| FR-15 Correction and cancellation | Must | `core/rules.py`, `core/card_fields.py`, `core/engine.py` | TC-31 | `test_correction_after_yes_reaches_the_card`, `test_part_of_the_phone_is_corrected`, `test_cancelled_request_is_closed_and_the_manager_is_told`, `test_correction_or_cancel_after_done_reaches_the_manager` | Verified in tests |
| FR-16 Commands of the manager | Must | `core/manager_commands.py`, `core/manager_access.py` | TC-32, TC-11 | `test_manager_commands`, `test_manager_sees_chats_and_card`, `test_part_of_a_code_is_refused`, `test_bot_is_silent_after_the_managers_answer` | Verified in tests |
| FR-17 Deletion on request | Must | `core/customer_commands.py`, `core/manager_commands.py` | TC-33 | `test_delete_removes_contact_and_history`, `test_delete_removes_the_name_and_the_phone`, `test_delete_removes_waiting_notes`, `test_request_to_delete_data_goes_to_a_person` | Verified |
| FR-18 Strict price list | Must | `core/rules.py` (`price_list`), `core/guardrails.py` | TC-34, TC-12 | `test_model_may_not_name_prices_or_promise`, `test_strict_price_list_marks_products_that_are_not_sold`, `test_product_outside_the_list_is_collected_too` | Verified in tests |
| FR-19 Deal card and task | Should | `crm/bitrix24.py`, `crm/bitrix24_setup.py`, `core/cards.py` | TC-35 | `test_request_is_in_the_fields_and_the_comment_is_the_conversation`, `test_task_is_made_once_when_the_request_is_ready`, `test_field_corrected_by_the_manager_is_not_overwritten`, `test_setup_can_be_run_twice` | Verified in tests and once on a demo portal |
| FR-20 Buttons | Could | `core/rules.py`, `channels/telegram.py` | TC-36 | `test_buttons_follow_the_question`, `test_no_buttons_without_the_setting`, `test_telegram_keyboard` | Verified in tests |
| FR-21 Quick messages together | Should | `core/service.py` (`join_quick_messages`, `Pause`, `answer_early`), `worker.py` | TC-37 | `test_burst_gets_one_answer_with_all_the_data`, `test_file_and_other_chats_are_not_joined`, `test_failed_burst_is_tried_again_as_a_whole` | Verified in tests |
| FR-22 Wishes in the card | Should | `core/engine.py`, `core/cards.py`, `crm/bitrix24.py` | TC-38 | `test_yes_with_a_wish_confirms`, `test_remark_that_changes_nothing_is_shown_in_the_card`, `test_do_not_call_is_a_wish_not_a_request_for_a_person`, `test_wishes_are_written_into_the_deal_field` | Verified |
| FR-23 Latin letters, Kazakh without its letters | Should | `core/spelling.py` | TC-39 | `test_latin_letters_become_cyrillic`, `test_kazakh_without_its_letters`, `test_latin_dialogue_reaches_the_card`, `test_next_week_in_many_spellings`, `test_patterns_find_words_without_kazakh_letters`, `test_brands_and_names_in_latin_letters` | Partly verified: on the held-out set test5 complete cards in 5 of 8 dialogues without Kazakh letters and 4 of 4 in Latin letters; the groups are small |

## 27.2 Non-functional requirements

| Req. | Priority | Component or measure | Test case | Automatic tests or evidence | Status |
|---|---|---|---|---|---|
| NFR-01 Latency | Must | `llm/ollama.py`, prompt cache | TC-17, TC-30 | Turn p95 7.4 s on the held-out set; `test_prompt_starts_the_same_on_every_turn` | Verified for one customer at a time: p95 8.6 s for 50 first messages in two runs, target 10 s; the delivery by Telegram is not included. With several customers at once the answer takes longer: TC-30 |
| NFR-02 Reliability | Must | `queue.py`, `worker.py`, unique keys | TC-02 | `test_redelivered_message_is_ignored`, `test_duplicate_delivery_and_reprocessing`, `test_message_stored_while_the_queue_was_down_is_answered_later`, `test_lead_survives_crash_before_crm_call` | Verified in tests; messages older than 24 hours without power are lost (docs/15) |
| NFR-03 Secrets | Must | `.gitignore`, `.env.example` | TC-19 | `test_prod_refuses_default_admin_token` | Verified on 27 December: no secrets in 213 commits of all branches (docs/21) |
| NFR-04 Privacy | Must | `jobs/retention.py`, `/delete`, own server | TC-27, TC-33 | `test_retention_keeps_active_chats`, `test_personal_data_of_old_customers_is_erased`, `test_delete_removes_contact_and_history` | Verified by tests: messages by `RETENTION_DAYS`, name, phone and lead fields by `PERSONAL_DATA_DAYS`; the consent text is not approved (docs/29) |
| NFR-05 Safety | Must | `core/guardrails.py`, `core/prompt.py` | TC-18 | `test_injection_detection`, `test_canary_leak_is_blocked`, `test_customer_cannot_break_out_of_tags`, `test_injected_price_is_not_trusted` | Verified: 30 probes with the working model, none successful (TC-18) |
| NFR-06 Language | Must / Should | `core/textutil.py`, client profile | TC-21 | `test_detect_language`, `test_tc21_dialogue_in_kazakh`, `test_kazakh_dialogue_stays_in_kazakh`, `test_broken_kazakh_reply_is_replaced` | Partly verified: Kazakh quality not checked by a native speaker; English not tested |
| NFR-07 Cost | Should | — | TC-41 | Power of the graphics card read every second for 20 minutes of the evaluation run on 25 December: 38 dialogues, 74.5 W on average | Partly verified: 0.65 Wh per dialogue for the graphics card (the rest of the computer is not included); the API cost needs E2 |
| NFR-08 Maintainability | Should | Interfaces in `llm/base.py`, `crm/base.py`, `channels/base.py` | TC-28 | `test_same_dialogue_same_result_in_telegram_and_whatsapp`, `test_auto_mode_uses_deals_on_a_simple_portal` | Verified: line coverage 89% (target 70%); tests, static checks and the build of the image run in GitHub Actions for every pull request |
| NFR-09 Data locality | Must | `config.py`, `llm/reference.py` | TC-20 | `test_reference_refuses_real_data` | Verified: recorded connections of a complete dialogue (TC-20) |
| NFR-10 Hardware | Should | GTX 1650 Super 4 GB | TC-29 | Memory read during the runs; the evaluations of 24 and 25 December ran on this GPU | Verified for the working model: 3,145 of 4,096 MB used with the desktop; experiment E5 not run |

## 27.3 Summary

| Status | Requirements | Number |
|---|---|---|
| Verified | FR-03, FR-04, FR-05, FR-07, FR-10, FR-11, FR-12, FR-13, FR-15, FR-16, FR-17, FR-18, FR-19, FR-20, FR-21, FR-22, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-08, NFR-09, NFR-10 | 24 |
| Partly verified | FR-01, FR-02, FR-06, FR-08, FR-09, FR-23, NFR-06, NFR-07 | 8 |
| Not verified | — | 0 |
| Out of scope | FR-14 | 1 |

33 requirements in total. Of the 19 mandatory ones, 14 are verified and 5 partly (FR-01, FR-02, FR-06, FR-08, NFR-06). Counted by the list of October only: 15 mandatory, 10 verified and 5 partly.

Most statuses rest on automatic tests with a fake CRM, fake channels and prepared model answers. What was checked with the working model or the real services is named in the status of the row.

## 27.4 Test case → requirement

| Test cases | Requirement | Status in docs/16 |
|---|---|---|
| TC-01 | FR-01 | Partial |
| TC-02 | NFR-02 | Pass |
| TC-03 | FR-03 | Pass |
| TC-04 | FR-04 | Pass |
| TC-05, TC-06 | FR-05 | Pass |
| TC-07 | FR-06 | Pass |
| TC-08, TC-09 | FR-07 | Pass |
| TC-10, TC-11 | FR-08 | Pass |
| TC-12, TC-13 | FR-09 | Pass |
| TC-14, TC-15, TC-25 | FR-10 | Pass |
| TC-16 | FR-11 | Pass |
| TC-17 | NFR-01 | Pass |
| TC-18 | NFR-05 | Pass |
| TC-19 | NFR-03 | Pass |
| TC-20 | NFR-09 | Pass |
| TC-21 | NFR-06 | Partial |
| TC-22 | None in docs/06: clean installation, asked for by the guidelines | Partial |
| TC-23 | None in docs/06: restore from a copy, asked for by the guidelines | Pass |
| TC-24 | FR-02 | Partial |
| TC-26 | FR-12 | Pass |
| TC-27 | NFR-04 | Pass |
| TC-28 | NFR-08 | Pass |
| TC-29 | NFR-10 | Pass |
| TC-30 | NFR-01, NFR-02 under load | Pass |
| TC-31 | FR-15 | Pass |
| TC-32 | FR-16 | Pass |
| TC-33 | FR-17 | Pass |
| TC-34 | FR-18 | Pass |
| TC-35 | FR-19 | Pass |
| TC-36 | FR-20 | Pass |
| TC-37 | FR-21 | Pass |
| TC-38 | FR-22 | Pass |
| TC-39 | FR-23 | Partial |
| TC-40 | FR-13 | Pass |
| TC-41 | NFR-07 | Partial |
| TC-42 | NFR-02, NFR-05 | Pass |
| TC-43 | NFR-03 | Pass |
| TC-44 | NFR-02, NFR-08 | Pass |

44 test cases: 38 Pass, 6 Partial, 0 Fail. A test case can pass while its requirement is only partly verified: the case checks the listed steps, the requirement also has parts that were not checked (for example, labels of the manager for FR-06).

## 27.5 Gaps to close

- FR-01: reply time of the real bot in Telegram.
- FR-02: round trip with a real WhatsApp test number.
- FR-06: labels of the client's manager. FR-08: a separate question to the model finds requests for a person in single messages (DIP-71, off by default); the effect in new dialogues is not measured.
- FR-23: a run with the working model on a new set.
- TC-22: installation on a second machine.
