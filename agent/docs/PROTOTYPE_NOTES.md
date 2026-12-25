# Notes on the prototype: what was checked and which limitations remain

These notes describe the first version (beginning of December 2026). The present state is in the README, docs/15 and docs/16.

## How the code was checked

| Check | Result |
|---|---|
| Automatic tests (`pytest`) | 163 tests pass on SQLite (one test is only for PostgreSQL); the same tests pass on PostgreSQL 16 and Redis 7 |
| Migrations | Alembic upgrade → downgrade → upgrade on SQLite and PostgreSQL; the schema after the migration is equal to the models (autogenerate finds no difference) |
| Static checks | `ruff` and `mypy` without remarks |
| Docker | the image is built; `docker compose up` starts Postgres, Redis, Qdrant, migrate, api, worker, telegram; loading of the price list, `/health`, `/chat`, signed WhatsApp webhook → queue → worker → reply, Telegram bot (against a test server of the Telegram API): everything works |
| Ollama | the path was checked with a real Ollama and `bge-m3` on the CPU and the small model `qwen2.5:1.5b` (without a GPU, only to check the whole path); the measuring script `bench_ollama.py` works |
| Evaluation bench | the "oracle" gives 1.0 for all field metrics on dev and test |

Bitrix24, WhatsApp Cloud API and Telegram were checked on fake servers (tests with `respx` and test services). With real accounts they have to be checked when they are connected ([RUNBOOK](../RUNBOOK.md), sections 7–9).

## What the run with a small model showed

The run of `qwen2.5:1.5b` on the CPU (not the target configuration, just the smallest model) showed typical errors of small models. For each of them the code has a separate protection:

| What the model did | Protection in the code |
|---|---|
| Filled all fields at random: deadline "today", "house", amount "1", budget | the deadline, the type of object, the way of delivery, the city, the amount and the budget are stored only if the customer said it in his own words (`grounding` in YAML); flag `ungrounded:<field>` |
| Wrote "not specified", "default", "отсутствует" ("missing") instead of an empty string | such values count as empty |
| Invented a phone number ("87777777777", "999 999 9999") | a phone is accepted only if its digits are in the messages of the customer |
| Wrote the city in Latin letters or with a Latin "A" ("Astana", "Aстана"), or distorted ("Koshty") | the city is brought to one spelling; if the model did not understand it, the code takes the city from the text by the list `cities` |
| Did not extract a clear choice ("заберу сам", "I will pick it up"; "сегодня", "today") | the code takes such simple choices itself by keywords, if exactly one value fits; flag `cue:<field>` |
| Changed a product description that was already known ("10 секций" → "8 секций", 10 sections → 8 sections) | a change of the description with numbers is accepted only if the customer wrote these numbers |
| Answered with a signature "Консультант Altay Santeh Opt" ("consultant of …") or without a question | the reply is completed or replaced by the question about the next missing field |
| Repeated an old question (about the city when the city was known) | if the question of the model is not about the needed field, it is replaced by the question of the code |
| Named a price "per piece" multiplied by the amount (72,000 tenge per piece) | the price must be in the found fragments of the price list or in replies already sent, otherwise the reply is replaced |
| Set `understood=false` itself although it had understood everything | "not understood" counts only if no field was added in the turn |
| Ollama sometimes returned HTTP 500 when generating JSON by a schema, and with the same seed the repeat failed in the same way | the repeat after an error is sent with a short additional instruction, so that the request differs; the text of the error is stored in the trace |

After these corrections the first dialogues of the dev set reach a confirmed request with correct fields even with a 1.5B model on the CPU. This is the argument for the diploma: the engineering layers (state machine, checks, rules) make a small local model fit for the task. How much exactly is measured by B2 and the ablations A1/A2 on the server.

## Known limitations

1. **Invented statements without numbers.** The checks catch prices, percentages, phone numbers and words of promise (free, discount, special offer, guarantee, instalments). A phrase like "привезём завтра" ("we will bring it tomorrow") without numbers and these words is not caught. The prompt and the short length of a reply close this partly; only a check by the manager closes it completely. This belongs in the section about limitations.
2. **Prices in a reply are not calculated again.** The model may add or multiply prices; such a reply is blocked as unsupported, and the customer gets "точную цену уточнит менеджер" ("the manager will clarify the exact price"). It is better to calculate the total in code (possible development).
3. **Keywords of the rules.** The lists of words for the handoff, deadlines and cities were written by hand. Indirect requests ("наберите меня", "give me a call") and indirect complaints are left to the model (`needs_human`). This has to be measured separately on the test set.
4. **Kazakh.** The prepared questions in Kazakh are in `config/qualification.yaml` (`fallback_questions_kk`); a native speaker should check them. The quality of Kazakh replies of 3–4B models is clearly lower than in Russian: this can be seen already with 1.5B.
5. **One model on 4 GB.** The GTX 1650 Super holds one 3–4B model, and requests are processed one after another. For one client this is enough (up to tens of dialogues a day are expected), but when many messages come at once the replies wait in the queue.
6. **WhatsApp.** Free text only within 24 hours after the message of the customer; template messages (for reminders later than 24 hours) are not implemented.
7. **Media.** Photos and voice messages are not recognised: the agent asks to write text. The caption of a photo is read.
8. **The sets for the evaluation are synthetic** and written by the author; real anonymized dialogues (T1) have to be added after the client's consent.
