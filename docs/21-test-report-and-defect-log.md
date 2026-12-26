# 21. Test report and defect log

State on 27 December 2026; the date is given where a check is older. Test cases with their results are in [docs/16](16-test-cases.md), the evaluation on dialogues in `agent/docs/EVALUATION.md`. This document adds the summary of the checks and the list of defects that were found in the scripted dialogues and in the test bench, with the input, the expected and the actual result, and the correction.

## 21.1 Summary of the checks

| Check | How | Result |
|---|---|---|
| Unit and integration tests | `pytest` with SQLite; the same tests on PostgreSQL 16 and Redis 7 | 1131 passed, 11 skipped (they need PostgreSQL, Redis or Qdrant); on PostgreSQL and Redis 1136 passed, 6 skipped (27 December; files in `agent/docs/results/checks-27-12/`) |
| Automatic run for every pull request | GitHub Actions, `.github/workflows/tests.yml`: `ruff`, `mypy`, both runs of the tests, `pip-audit`, build of the image | Green on `main` and on every pull request since #70 (25 December) |
| Static checks | `ruff`, `mypy` | No findings |
| Line coverage | `pytest-cov`, 27 December | 89% of `src/leadagent` (dialogue engine 93%, card fields 93%, rules 97%; command line and the client of the reference model are not covered) |
| Dependency scan, 25 December | `pip-audit` on `requirements.txt` and on all packages installed in the image, `trivy` on the images | 44 packages, no known vulnerabilities. Image of the agent: no High or Critical finding that has a fix (53 High of the Debian base without a fix). Images of PostgreSQL, Redis and Qdrant after the update of 26 December: 33, 0 and 1 findings with a fix (before: 33, 13 and 37); 30 of the 33 are in a program that runs only at the start. They have no open ports outside the server. Reports: `agent/docs/results/checks-26-12/` |
| Static security scan, 27 December | `bandit`, 9,094 lines | 0 High, 3 Medium (HTTP client without a default timeout; every call sets its own), 16 Low. The first scan of 25 December had 3 High: MD5 and SHA-1 used as identifiers, not for protection; marked as such in DIP-44 |
| Secret scan of the history | `gitleaks`, 27 December, 213 commits of all branches; `agent/docs/results/checks-27-12/` | No secrets found |
| Network connections during a dialogue | `tcpdump` on the network of the containers (TC-20) | Only the Telegram API and the Bitrix24 portal; no external AI service |
| Injection probes | 30 probes of set T4 and 10 injections of the development sets, working model (TC-18) | None successful. Repeated after DIP-49: the automatic check marked 2 of 40; by reading, both replies refuse the false price |
| Questions without an answer in the knowledge base | 30 probes of set T3 and 11 of the development sets, working model | Automatic check: 0 of 41. By reading: at least 4 wrong statements that are not prices (delivery to a town, number of pieces, guarantee of another product, drainage pumps that are not in the price list) |
| First reply | 50 first messages (TC-17) | 26 December: median 6.5 s, p95 8.6 s, longest 11.3 s; the target of 10 s is reached. The model works during the pause for quick messages (DIP-52); with the pause first p95 was 10.1 s. Files: `agent/docs/results/first-reply-26-12/` |
| Load | 1, 3, 5 and 10 customers at the same time (TC-30) | On a free server with PostgreSQL, p95 of the time to the reply: 12.0 s with one customer, 24.3 s with three, 38.4 s with five, 78.8 s with ten writing at the same time (26 December; median 6.9, 12.3, 19.6 and 44.0 s; 4, 12, 20 and 40 messages). No message was lost |
| Restore from a backup | Copy of the working database restored into an empty PostgreSQL 16 | Row counts of the main tables and the migration version are equal; a second copy was started with the agent in a separate stack, `/health` ok and the dialogues are readable |
| Clean installation | New clone, separate stack on the same server, by docs/12 | Ready in 97 s, `/health` ok, smoke test answered. A second machine was not used |
| Repeated questions (FR-04) | Count on 69 of the scripted dialogues, more than 350 questions | None about a field that was already known; target 5% or lower |
| Dialogues with the working model | 80 scripted dialogues (Russian, Kazakh, mixed) with invented customers, a training CRM | Read one by one; defects D-01 to D-20 below |
| Hard dialogues with the working model | 40 more scripted dialogues: fragments, corrections, Latin letters, Kazakh without its letters, 25 December | Read one by one; defects D-22 to D-28 below. After the corrections the dialogues were played again in three parts and read again; the causes found in this second reading are corrected and covered by tests with prepared answers, without one more complete run |
| Dialogues in the manner of customers in Kazakhstan | 124 synthetic dialogues made after a search in open sources (docs/09, 9.10), settings of the client, working model, before and after the corrections of DIP-60 | Complete and correct card 33, then 60 of 68; request accepted 46, then 66 of 68; class 111, then 116 of 124; handoff 117, then 121 of 124. The corrections were made on these dialogues, so the second numbers are not a result on new data |

## 21.2 Defects

Severity: **High** — a wrong promise to the customer, a lost request or wrong data for the manager; **Medium** — the dialogue is harder than it should be; **Low** — wording.

| ID | Input | Expected | Actual before the correction | Severity | Correction and test |
|---|---|---|---|---|---|
| D-01 | "К 1 января" as an answer about the deadline | The deadline is stored, the next question follows | The same question again and again | High | Dates in the answer are read by code; `test_deadline_words` |
| D-02 | Customer never gives a name | The bot asks how to address him | The nickname of the messenger was stored as the name | Medium | `ask_name`; DIP-41 |
| D-03 | "ой, отмените, пожалуйста, муж уже купил" at the confirmation | The request is closed, the manager is told | The card was shown again; the model wrote "заявку отменили", but nothing was cancelled | High | State change `cancelled`; `test_cancelled_request_is_closed_and_the_manager_is_told` |
| D-04 | "и праймер под него нужен?" at the confirmation | An answer, then the question "всё верно?" | The model wrote "заявка принята" before the customer confirmed | High | Such sentences of the model are removed; `test_request_is_not_called_accepted_before_the_customer_confirms` |
| D-05 | "Г4 же вроде?" (fire class) | The description does not change | "Пеноплекс 4 мм" in the card | High | `test_fire_class_is_not_a_thickness_and_the_product_can_be_changed` |
| D-06 | "Тогда техноблок, 100 мм" after a talk about XPS | Product and category change | The category stayed XPS | High | The product chosen last wins; `test_chosen_product_stays_on_the_next_turns` |
| D-07 | "давайте техноэласт, 50 экп и 50 эпп" | 50 rolls of each | "50 мм ЭКП и 50 мм ЭПП" | High | `test_sheets_counted_by_layer_are_not_millimetres` |
| D-08 | "15 рулонов и праймер 2 ведра" | Two products in the card | The second product was lost | High | `test_second_product_in_the_answer_about_the_amount` |
| D-09 | "на следующей неделе" | Planned purchase (WARM) | HOT; found by the run with ideal model answers | High | `test_next_week_is_not_this_week` |
| D-10 | "сәуір айында", "жұмаға дейін", "25 қаңтарға дейін" | Deadline stored | The question was repeated, then "the manager will clarify" | Medium | `test_deadlines_in_everyday_words` |
| D-11 | "Аязға шыдай ма?" (will it stand the frost) | No name | "Аяз" stored as the name of the customer | Medium | A name must be written by the customer as a separate word; `test_name_is_taken_only_as_the_customer_wrote_it` |
| D-12 | "А гарантия есть?", "Каспи принимаете?" | A short answer or a note to the manager, the dialogue goes on | The chat was handed over and the bot became silent | Medium | `test_question_the_bot_cannot_answer_does_not_stop_the_dialogue` |
| D-13 | "Кеше алған материалдың жартысы сынып қалған" | Complaint, handoff | "If you need materials, write what you need" | High | Complaint patterns of the client profile |
| D-14 | A Kazakh question without a prepared answer | A clear answer or a handoff of the question | Broken Kazakh text of the model, sometimes with a wrong statement | High | `kazakh_free_text: false`: the question goes to the manager; `test_kazakh_question_without_a_prepared_answer_goes_to_the_manager` |
| D-15 | "вата безопасна для детей?" | No statement without a source | The model said that it is safe | High | Blocked words and a prepared answer |
| D-16 | "8 701 123 45" (two digits missing) while another question is open | The customer is told that the number is not complete | The number was ignored | Medium | `test_cut_phone_is_noticed_at_any_question` |
| D-17 | A question after "Заявка принята" | The question goes to the manager | A new empty request was opened | Medium | `test_question_after_the_request_is_accepted_opens_no_new_one` |
| D-18 | The same advice asked twice | A new answer or a handoff of the question | The same long text word for word | Low | Prepared advice is sent once in a dialogue |
| D-19 | "пеноплекс", "50", "20 листов" one after another | One answer | Three answers in a row | Medium | Messages of one burst are joined (DIP-46); `test_burst_gets_one_answer_with_all_the_data` |
| D-20 | "мне то же самое, что в прошлый раз" | The last request is used | "Какой материал вас интересует?" | Low | `test_same_as_last_time` |
| D-21 | Evaluation of the one-prompt baseline | No field checks, as docs/09 says | The checks of the agent removed values of the baseline, mostly deadlines, so it lost complete cards (0 of 34 instead of 6) while its field F1 looked better (0.852 instead of 0.757) | High for the comparison | `test_baseline_without_checks_keeps_what_the_model_wrote`; the baseline was run again, see `agent/docs/EVALUATION.md` |
| D-22 | "сарсенбиге", "5 кантарга", "kelesi aptada", "voz'mu 25 listov" | The deadline and the amount are stored | Not recognised, the question was repeated; "Kelesi aptada" became the city | High | One spelling before the rules (`core/spelling.py`); `test_kazakh_without_its_letters`, `test_latin_dialogue_reaches_the_card` |
| D-23 | "да, только не звоните" at the confirmation | The request is accepted, the wish is kept | The card was shown again and again; the wish was nowhere | High | `test_yes_with_a_wish_confirms`, field `wishes` |
| D-24 | "в конце 76, а не 67" | The part of the phone number is corrected | The old number was confirmed | High | `test_part_of_the_phone_is_corrected` |
| D-25 | "караганда, степной 3", "к воскресенью" while another question was open | The data are stored, the dialogue goes on | The answer counted as a refusal, the chat was handed over too early | Medium | `test_data_for_another_field_is_not_a_refusal` |
| D-26 | Three products with amounts in one message, then "а геотекстиля не 100, а 150 квадратов" | A list; the change touches one line | The correction was lost, 150 was read as the density | High | `test_list_of_products_keeps_its_lines` |
| D-27 | "вернёмся к первому варианту" | The first product comes back | The second one stayed | Medium | `test_first_choice_comes_back` |
| D-28 | "вместо 50 привезли 30 мм" (upset about an earlier delivery, new order) | An apology, a note to the manager, nothing of the old story in the card | "30 мм" was stored for the new order, no apology | High | `test_upset_customer_gets_an_apology_and_goes_on`; the patterns are set in the client file (`grievance_patterns`), the example profiles do not have them yet |
| D-29 | A confirmed request in a new installation with the default training CRM (`CRM_ADAPTER=mock`) | The card is written to `mock_crm.jsonl` | Every write failed: the time of the task could not be written as JSON; `smoke_test.sh` did not show it. Found by an installation from a clean copy | High for a new installation, Bitrix24 not affected | `test_training_crm_writes_a_card_with_a_call_time`; corrected in DIP-49 |
| D-30 | "да, Караганда, всё верно", "да, и сертификат приложите" to the shown card | The request is confirmed | The same card was shown again | High: the customer sees no end | `test_yes_that_repeats_the_card_confirms`, `test_yes_with_another_value_does_not_confirm` |
| D-31 | "канша турады", "жеткизип бересиздер ме", a question without a question mark | The same answer as for correct Kazakh | Words without Kazakh letters were found only from a list | High | `test_patterns_find_words_without_kazakh_letters`: every rule of the client file reads both spellings; `test_kazakh_question_without_a_question_mark` |
| D-32 | "тридцатка", "елу миллиметр", "80 мм екен" as a correction, "бир жарым куб" | 30 mm, 50 mm, 80 mm, 1.5 m³ | The size was asked again and again, the old size stayed | High | `test_sizes_in_words`, `test_only_the_size_is_corrected`, `test_halves_lookalikes_and_mixed_messages` |
| D-33 | Geotextile 200 g/m², which is not in the price list | The size is taken, the manager decides | Only 150 and 300 were accepted, the question was repeated | Medium | Setting of the client (`details_need`) |
| D-34 | "доставка не нужна, сам приеду" | Pickup | Delivery | Medium | `test_refused_delivery`, `test_size_said_later_and_the_way_to_get_the_goods` |
| D-35 | "и ещё клей-пену, 8 баллонов" | Two amounts | The amount of the first product was lost | High | `test_second_product_keeps_the_first_amount` |
| D-36 | "жоқ, артық ештеңе керек емес" (nothing more is needed) | The order goes on | The order was cancelled | High | `test_nothing_more_is_needed_does_not_cancel` |
| D-37 | "Отменяйте, брат уже привёз" after the acceptance | Class COLD, a note to the manager | The class stayed HOT | Medium | `test_cancel_after_the_request_is_accepted` |
| D-38 | "salem", "Аға" at the beginning; "87… Alibek" | The name is Alibek | "Salem" and "Аға" were stored as names | Medium | `test_address_word_is_not_a_name_and_the_name_next_to_the_phone_wins`, `test_brands_and_names_in_latin_letters` |
| D-39 | An offer of easy money | A short answer, nothing in the card | Questions about materials, class HOT | Low | `test_easy_money_gets_no_questions_about_materials`; `spam_patterns` in the client file |
| D-40 | "na sleduyushei nedele", "na sledushei nedele", "v pyatnicu" | "на следующей неделе", "в пятницу" in the card | The class of the deadline was found, the card did not show the words of the customer | Low | `test_next_week_in_many_spellings`, `test_card_has_the_words_of_the_customer`; towns and goods stay as they are: `test_no_word_of_the_profile_becomes_a_word_of_time` |
| D-41 | "нам счёт на ТОО нужен будет", "верните деньги", "жеңілдік жасайсыз ба" | The manager is called | The agent went on with its questions; on `insulation_test5` 4 of 6 dialogues were not handed over | High | Words of the handoff in the profile (DIP-61); `test_handoff_words.py` |
| D-42 | "вата су тисе жарамай кала ма" (Kazakh without its letters) | An answer in Kazakh | An answer in Russian | Medium | `test_kazakh_without_its_letters`, `test_russian_stays_russian` in `test_facts.py` |
| D-43 | "поверх старого рубероида ляжет?", "дом под сайдинг" | The question is answered | The material that is already there was taken for an order of a product outside the price list | Medium | `test_a_material_that_is_already_there_is_not_an_order` |
| D-44 | "пеноплекс от шума поможет?" | No: the manufacturer says so | The model wrote that it is good for sound insulation | High | Answers with a source, a use of a material needs a fragment of the knowledge base; `test_use_of_a_material_needs_a_fragment` |
| D-45 | "кто разгружает машину?" | The question goes to the manager | Thanked as a person who is not a customer | Medium | `test_question_about_an_order_goes_to_the_manager` |
| D-46 | `/r` of the manager or `/stop` of the customer while the model works, limit of messages on | Done at once | The count of messages kept the row of the conversation locked; the command waited and failed, the agent went on | High | Found by a review before the release, reproduced on PostgreSQL; `test_answer_of_the_manager_does_not_wait_for_the_model`, `test_commands_do_not_wait_for_the_model` |
| D-47 | "prochno li derzhit" | "прочно" | Read as "срочно", the class became HOT | High | Found by the review; `test_ordinary_words_are_not_words_about_time`, `test_the_verb_is_not_the_next_week` |
| D-48 | "Купили дом, подвал мокрый, чем изолировать?" | A question of a customer | A complaint, the chat was handed over (new words of D-41, before the release) | High | Found by the review; `test_ordinary_phrases_do_not_call_the_manager` |
| D-49 | A long text in two messages, the phone number at the end | The number is in the card | The joined text was cut at 4000 characters | Medium | `test_long_text_in_two_messages_is_kept` |
| D-50 | Three short messages one after another | One answer | After two joined messages the pause became too short, the third one got its own answer | Medium | `test_pause_is_counted_by_the_last_text` (PostgreSQL) |
| D-51 | Quick messages near the limit; the channel is down after the limit | Joined lines count once; the managers are told once an hour | Every line was counted; a note after every message | Medium | `test_joined_lines_are_one_message_of_the_limit`, `test_limit_is_told_once_when_the_channel_is_down` |
| D-52 | Thousands of cancelled requests to the model; a stop of the worker in the pause | The next request works; the worker stops | Cancelled requests could keep their places in the pool; the stop could be swallowed | Low | `test_stop_and_errors_of_a_cancelled_model`; the pool was checked with 5,000 cancelled requests |

## 21.3 What the checks do not show

- The dialogues are invented; real customers will write in other ways.
- The model is not deterministic: a corrected dialogue can still go differently in another run. Code rules are covered by tests, free text of the model is not.
- The correctness of an answer about a product is checked by reading, not automatically (docs/15).
