# LLM Agent for Processing and Qualifying Leads from a Messaging Platform with CRM Integration

- **EN:** Development of an LLM Agent for Processing and Qualifying Leads from a Messaging Platform with CRM Integration
- **RU:** Разработка LLM-агента для обработки и квалификации лидов из мессенджера с интеграцией в CRM-систему
- **KZ:** Мессенджер арқылы келіп түскен лидтерді өңдеу және саралау үшін CRM жүйесімен біріктірілген LLM-агентін әзірлеу

| Role | Name |
|---|---|
| Student (individual project) | Madiyar Kenzhebayev, SE-2407, Astana IT University |
| Supervisor | Zhanna Bakirbaevna Sadirmekova, PhD, Associate Professor |

## Purpose

Small businesses receive leads in Telegram and WhatsApp in free text and at any hour. Some companies get more messages than one manager can answer; others, like the pilot client, get few requests, but nobody writes them into the CRM. The agent answers at once, asks only for the missing data, classifies the lead (HOT, WARM, COLD), writes a structured card to Bitrix24 and hands the chat to a manager when needed.

State on 27 December 2026: the bot works in Telegram with a demo portal of Bitrix24. It has been tested on synthetic dialogues; no real customer has used it yet.

## Results so far

Held-out set test5, 65 synthetic dialogues in the manner of customers in Kazakhstan, first run on 26 December 2026 ([evaluation report](agent/docs/EVALUATION.md)):

| | Agent | One prompt, the same model | Script |
|---|---|---|---|
| Complete and correct lead card | 24 of 49 | 9 of 49 | 2 of 49 |
| Class HOT, WARM or COLD correct | 53 of 60 | 41 of 60 | 33 of 60 |
| Handoff to a manager found (target 0.90) | 2 of 6, **not reached** | 2 of 6 | 1 of 6 |

On the next held-out set, test6 (72 dialogues, 27 December), after corrections of the handoff: 17 of 30 handoffs and 23 of 49 complete cards, one prompt 15 and 16. The advantage in the cards is not proven there, and the corrections did not bring a proven improvement.

The first reply comes within 8.6 s in 95% of the cases for one customer at a time. The limits are in [docs/15](docs/15-known-limitations.md).

Pilot client: TOO «RUKUS», Karaganda (technical insulation, membranes, waterproofing, XPS; B2B). The first analysis was made for a plumbing and heating supplier; the client changed in December 2026 ([docs/11](docs/11-supervisor-feedback.md), [docs/18](docs/18-qualification-rules.md)). Profiles for other businesses are in `agent/profiles/`.

## Functionality

- Text dialogues in Telegram, Russian first, Kazakh supported. The WhatsApp Cloud API adapter is written and covered by tests with a fake server; it has not been used with a real number yet.
- Questions only for missing lead fields; prices only from the client's price list; stock, delivery dates and orders are never promised, the manager confirms them.
- Lead card as validated JSON; one Bitrix24 lead or deal per request, updated after every message until a manager takes it over. The customer can correct or cancel the request.
- Handoff to a manager on request, complaint, file or errors; commands for the manager in Telegram.
- Deletion of the customer's data on request and after a set time.
- Traces of every model call and an evaluation harness with baselines.

## Architecture in short

Local open-weight LLM in Ollama, retrieval with bge-m3 and Qdrant, Python and FastAPI, PostgreSQL, Redis queue, Telegram Bot API, WhatsApp Cloud API, Bitrix24 REST API. No customer data goes to external AI services; a comparison with a hosted reference model on synthetic data is planned (E2) and has not been run yet. Details: [docs/05](docs/05-technology-comparison.md), [docs/07](docs/07-architecture-and-diagrams.md).

## Quick start

Needed: Linux with Docker and Compose, git, [Ollama](https://ollama.com/download) and about 30 GB of free disk space. A graphics card with 4 GB makes the answers quick; without it the system starts, but one answer can take longer than the limit of 30 s; then raise `LLM_TIMEOUT_S` (not measured). Tokens are not needed for the first start: the training CRM is used. Full instructions: [docs/12-deployment.md](docs/12-deployment.md).

```
git clone https://github.com/Wolfenste1n/diploma-Madiyar.git
cd diploma-Madiyar/agent
cp .env.example .env               # then random passwords; tokens of the channels can wait
sed -i "s/^ADMIN_TOKEN=.*/ADMIN_TOKEN=$(openssl rand -hex 24)/; s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 16)/" .env
cp data/kb_demo/* kb/              # demo price list and FAQ
ollama pull bge-m3 && ollama pull qwen3.5:4b
docker compose up -d --build       # PostgreSQL, Redis, Qdrant, migrations, API, worker
docker compose run --rm api leadagent ingest /app/kb
bash deploy/smoke_test.sh          # health and one test message
```

Then open `http://127.0.0.1:8000`, paste `ADMIN_TOKEN` from `.env` and write to the agent, for example "Здравствуйте, нужен алюминиевый радиатор на 10 секций": the demo price list is about heating and plumbing. The profile of the pilot (insulation) is started as in [docs/20](docs/20-telegram-demo.md#the-same-demonstration-without-the-clients-data).

The same steps run on a new machine of GitHub Actions for every pull request (`agent/tests/integration/clean_install.sh`), with a stand-in for the model server.

- `/health` shows `llm: down`: Ollama listens only on 127.0.0.1 and the containers cannot reach it. Copy `deploy/ollama-override.conf` as its header says.
- Port 8000 is taken, or this is a second copy on the same machine: set `API_PORT` and `COMPOSE_PROJECT_NAME` in `.env` ([docs/12.2](docs/12-deployment.md#122-steps-on-the-server)).

Tests run outside the containers and need neither a GPU nor tokens (Python 3.12 or newer, in the folder `agent/`):

```
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pip install -e . && pytest -q
```

## Documentation

| Document | File |
|---|---|
| Project proposal | [docs/01](docs/01-project-proposal.md) |
| Evidence of relevance | [docs/02](docs/02-evidence-of-relevance.md) |
| Literature review and references | [docs/03](docs/03-literature-review.md), [references](docs/references.md), [papers/](papers/README.md) |
| Existing system comparison | [docs/04](docs/04-existing-system-comparison.md) |
| Technology comparison, hardware options | [docs/05](docs/05-technology-comparison.md) |
| Requirements specification | [docs/06](docs/06-requirements-specification.md) |
| Architecture and diagrams | [docs/07](docs/07-architecture-and-diagrams.md) |
| UX / prototype | [docs/08](docs/08-ux-prototype.md) |
| Verification and evaluation plan | [docs/09](docs/09-verification-and-evaluation-plan.md) |
| Project management and risks | [docs/10](docs/10-project-management-and-risks.md) |
| Supervisor feedback | [docs/11](docs/11-supervisor-feedback.md) |
| Deployment (administrator guide) | [docs/12](docs/12-deployment.md) |
| Interfaces and API | [docs/13](docs/13-interfaces-and-api.md) |
| Dependencies and licences | [docs/14](docs/14-dependencies-and-licenses.md) |
| Known limitations | [docs/15](docs/15-known-limitations.md) |
| Test cases | [docs/16](docs/16-test-cases.md) |
| Operator guide (user guide) | [docs/17](docs/17-operator-guide.md) |
| Qualification rules (HOT, WARM, COLD) | [docs/18](docs/18-qualification-rules.md) |
| Pilot baseline | [docs/19](docs/19-pilot-baseline.md) |
| Telegram demonstration | [docs/20](docs/20-telegram-demo.md) |
| Test report and defect log | [docs/21](docs/21-test-report-and-defect-log.md) |
| Project charter | [docs/22](docs/22-project-charter.md) |
| Risk register with costs | [docs/23](docs/23-risk-register.md) |
| Plan and progress | [docs/24](docs/24-plan-and-progress.md) |
| Architecture decision records | [docs/25](docs/25-decision-records.md) |
| Standards and requirements of Kazakhstan | [docs/26](docs/26-standards-and-national-requirements.md) |
| Traceability from requirements to tests | [docs/27](docs/27-traceability.md) |
| Data sheet, ethics, accessibility | [docs/28](docs/28-data-and-ethics.md) |
| Text about personal data (draft) | [docs/29](docs/29-consent-text.md) |
| Search protocol of the literature | [docs/30](docs/30-literature-search-protocol.md) |
| Contribution statement (draft) | [docs/31](docs/31-contribution-statement.md) |
| Evaluation: conditions, results, limits | [agent/docs/EVALUATION.md](agent/docs/EVALUATION.md) |
| Changes by tag and pull request | [CHANGELOG.md](CHANGELOG.md) |
| Thesis text (draft, LaTeX) | [thesis/](thesis/) |

## Repository structure

```
docs/        documentation listed above
diagrams/    Mermaid sources (*.mmd) and PNG exports
prototype/   mock-ups of October 2026 for the first candidate of the pilot
papers/      sources of the review, table of licences
report/      report of pre-defense 1 (October 2026)
thesis/      draft of the thesis text (LaTeX)
MadiyarDiplom.pptx   slides of pre-defense 1 (October 2026); they describe the earlier design
slides/              slides for the readiness assessment, January 2027 (draft)
agent/       the application
  src/leadagent/   channels/, core/, retrieval/, llm/, crm/, db/, jobs/, eval/
  tests/           automatic tests
  migrations/      database schema (Alembic)
  config/          business rules (YAML); profiles/ has ready sets for several businesses
  data/kb_demo/    demo knowledge base (no real customer data)
  eval/            evaluation dialogues and experiment configurations
  deploy/          installation, client stacks, backup
  docs/            evaluation report and results of the runs
  RUNBOOK.md       step-by-step guide for the server
```

## Status and releases

| Tag | Content |
|---|---|
| `prob-period-1` | Analysis and design (October 2026) |
| `readiness-1` | Planned for January 2027: Telegram, Bitrix24, evaluation on synthetic held-out sets |
| `pre-defense-2` | Planned for May 2027: WhatsApp, final experiments, complete thesis text |
| `final-defense` | Planned for June 2027: final release |

`main` holds the version that runs on the server. Every pull request is checked by GitHub Actions (`.github/workflows/tests.yml`): ruff, mypy, the tests on SQLite and on PostgreSQL with Redis, a scan of the packages and the build of the image. Changes are listed in [CHANGELOG.md](CHANGELOG.md). The plan and the state of the tasks are in [docs/24](docs/24-plan-and-progress.md).

## Working conventions

- Every work item is a YouTrack task `DIP-<n>`; branch `DIP-<n>-<slug>`; commit `DIP-<n>: <what changed>`.
- Changes go through a pull request that references the task and states how the work was checked.
- Secrets and personal data are never committed; only `agent/.env.example` with placeholders.
