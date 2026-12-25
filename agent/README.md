# LeadAgent: an agent that processes and qualifies leads

Diploma project "LLM Agent for Processing and Qualifying Leads from a Messaging Platform with CRM Integration". The pilot client is TOO «RUKUS», Karaganda: technical insulation, membranes, waterproofing, XPS (B2B). There are ready profiles for other businesses too: building materials, plumbing and heating.

The agent answers customers in Telegram (WhatsApp is written and covered by tests, but has not run with a real number yet), collects the request with one question at a time (what is needed, city, delivery or pickup, phone), shows the customer the card for confirmation, gives it the class HOT / WARM / COLD and creates a lead in Bitrix24. Difficult cases (a request for a manager, a complaint, payment by instalments, a contract) are passed to the manager at once.

The language model works **locally** through Ollama (home server with GTX 1650 Super 4 GB). No external API is used in the work with customers; a comparison with a cloud model on synthetic dialogues is planned (E2), but has not been made yet.

## How it is built

```
Telegram (long polling) ─┐                     ┌─> Ollama: language model (GPU)
WhatsApp (webhook) ──────┼─> Redis queue ─> worker ─> Qdrant + bge-m3 (price list and FAQ, CPU)
test chat /chat ─────────┘          │          ├─> PostgreSQL (dialogues, leads, model traces)
                                    │          └─> Bitrix24 (lead + note to the manager)
                              API (FastAPI)
```

The main principle: **the model only writes the text of the reply and extracts fields; the code makes the decisions.**

- The state of the dialogue is changed by a state machine (`core/state_machine.py`), not by the model.
- The code decides which question comes next, by `config/qualification.yaml`; the model only words it.
- The class of the lead is computed by the rules in YAML; the opinion of the model is stored separately for comparison.
- The answer of the model is checked by a JSON schema (one repeat with the text of the error).
- Fields the customer did not name (deadline, type of object, amount, city) are dropped: small models often fill them by guessing.
- Prices, percentages and phone numbers in a reply must be in the price list or the FAQ, otherwise the reply is replaced by a safe phrase. With `price_list.model_prices: false` the model names no amounts at all: the code writes the lines of the price list. The agent does not promise stock, a date or that an order is possible; the manager confirms this. The text of a customer cannot "close" its block in the prompt or imitate a block of the knowledge base.
- Errors of the model, the CRM or the channel do not lose the lead: a message stays in the queue until it is processed; if Bitrix24 is not available, the manager is told at once anyway and the card is written later.
- A question the customer passes over is asked at most twice (up to five times if the customer asks something himself or promises to answer); then the field gets the mark "уточнит менеджер" ("the manager will clarify").
- Telegram and WhatsApp are processed by the same engine and rules, so the agent behaves in the same way; only the features of the channels differ (the button "Отправить номер", "send the number", in Telegram; the 24-hour window in WhatsApp).
- The lead in Bitrix24 appears with the first useful message and is updated after each one. As soon as the manager has answered the customer or changed the card, the agent does not touch it any more.
- If the manager has answered the customer from the WhatsApp Business app, the agent becomes silent in this chat.

## Structure

| Folder | Content |
|---|---|
| `src/leadagent/core` | dialogue engine, state machine, rules, prompt, reply checks, lead card, synchronisation with the CRM |
| `src/leadagent/channels` | Telegram and WhatsApp Cloud API |
| `src/leadagent/crm` | Bitrix24 (inbound webhook) and a training CRM |
| `src/leadagent/llm` | client of Ollama, client of the reference model (evaluation only), test model |
| `src/leadagent/retrieval` | embeddings, Qdrant, loading of the price list and the FAQ with checks and a smoke test |
| `src/leadagent/eval` | evaluation: sets of dialogues, metrics, baselines B1/B2 |
| `config/qualification.yaml` | business rules: required fields, order of questions, classes, handoff to a manager |
| `kb/` | price list and FAQ of the client on the server (empty in the repository; demo data are in `data/kb_demo`) |
| `profiles/` | ready business profiles: technical insulation (pilot), building materials, plumbing and heating |
| `clients/` | data of clients on the server (created by `deploy/new_client.sh`, never in git) |
| `eval/` | sets of dialogues, configurations of the experiments |
| `deploy/` | settings of Ollama for 4 GB, setup of the server, backup, check after the start |
| `tests/` | automatic tests, with the acceptance tests of docs/16 |

## Quick start on a laptop (a Mac M1 works too)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pip install -e .
# Ollama: https://ollama.com/download, then
ollama pull qwen3.5:4b && ollama pull bge-m3
export DATABASE_URL=sqlite+aiosqlite:///./data/leadagent.db QDRANT_PATH=./data/qdrant ADMIN_TOKEN=dev
leadagent ingest               # load the demo price list from data/kb_demo
leadagent dev                  # API + worker in one process
# open http://127.0.0.1:8000, enter the token dev and write a message
```

## Start on a server

Step by step: [RUNBOOK.md](RUNBOOK.md). In short:

```bash
bash deploy/server_setup.sh                           # driver, Docker, Ollama, models, .env
docker compose up -d --build                          # Postgres, Redis, Qdrant, API, worker
cp data/kb_demo/* kb/                                 # demo price list; for a client, his files
docker compose run --rm api leadagent ingest /app/kb  # price list and FAQ
docker compose --profile telegram up -d               # Telegram bot
bash deploy/smoke_test.sh                             # check
```

## Tests and checks

```bash
pytest -q                 # engine, channels, Bitrix24, API, queue, migrations, evaluation bench
ruff check src tests scripts && mypy src
# the same tests on real PostgreSQL and Redis:
TEST_DATABASE_URL=postgresql+asyncpg://... TEST_REDIS_URL=redis://... pytest -q
```

## Evaluation

The experiments, the metrics, the commands and the results are in [docs/EVALUATION.md](docs/EVALUATION.md).

```bash
leadagent eval eval/configs/rukus_agent_qwen35.yaml               # agent with the working model
python scripts/bench_ollama.py --models qwen3.5:4b qwen3:4b       # speed and memory of the models
python -m leadagent.eval.run --compare eval/results/rukus_agent_qwen35 eval/results/rukus_b1
```
