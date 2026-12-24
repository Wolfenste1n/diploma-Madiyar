# LLM Agent for Processing and Qualifying Leads from a Messaging Platform with CRM Integration

- **EN:** Development of an LLM Agent for Processing and Qualifying Leads from a Messaging Platform with CRM Integration
- **RU:** Разработка LLM-агента для обработки и квалификации лидов из мессенджера с интеграцией в CRM-систему
- **KZ:** Мессенджер арқылы келіп түскен лидтерді өңдеу және саралау үшін CRM жүйесімен біріктірілген LLM-агентін әзірлеу

| Role | Name |
|---|---|
| Student (individual project) | Madiyar Kenzhebayev, SE-2407, Astana IT University |
| Supervisor | Zhanna Bakirbaevna Sadirmekova, PhD, Associate Professor |

## Purpose

Small businesses receive leads in Telegram and WhatsApp. One manager cannot answer every message quickly, so leads wait, arrive with missing data or never reach the CRM. The agent talks to the customer, collects the data needed for qualification, classifies the lead (HOT, WARM, COLD), writes a structured lead card to Bitrix24 and hands the chat to a manager when needed.

Pilot client: TOO «RUKUS», Karaganda (technical insulation, membranes, waterproofing, XPS; B2B). The first analysis was made for a plumbing and heating supplier; the client changed in December 2026 ([docs/11](docs/11-supervisor-feedback.md), [docs/18](docs/18-qualification-rules.md)). Profiles for other businesses are in `agent/profiles/`.

## Functionality

- Text dialogues in Telegram, Russian first, Kazakh supported. The WhatsApp Cloud API adapter is written and covered by tests with a fake server; it has not been used with a real number yet.
- Questions only for missing lead fields; prices only from the client's price list; stock, delivery dates and orders are never promised, the manager confirms them.
- Lead card as validated JSON; one Bitrix24 lead or deal per request, updated after every message until a manager takes it over.
- Handoff to a manager on request, complaint, low confidence or errors.
- Traces of every model call and an evaluation harness with baselines.

## Architecture in short

Local open-weight LLM in Ollama, retrieval with bge-m3 and Qdrant, Python and FastAPI, PostgreSQL, Redis queue, Telegram Bot API, WhatsApp Cloud API, Bitrix24 REST API. No customer data goes to external AI services; a comparison with a hosted reference model on synthetic data is planned (E2) and has not been run yet. Details: [docs/05](docs/05-technology-comparison.md), [docs/07](docs/07-architecture-and-diagrams.md).

## Quick start

Full instructions: [docs/12-deployment.md](docs/12-deployment.md).

```
git clone https://github.com/Wolfenste1n/diploma-Madiyar.git
cd diploma-Madiyar/agent
cp .env.example .env               # set ADMIN_TOKEN and POSTGRES_PASSWORD; tokens of the channels can wait
cp data/kb_demo/* kb/              # demo price list and FAQ
ollama pull bge-m3 && ollama pull qwen3.5:4b
docker compose up -d --build       # PostgreSQL, Redis, Qdrant, migrations, API, worker
docker compose run --rm api leadagent ingest /app/kb
bash deploy/smoke_test.sh          # health and one test message
```

Tests run outside the containers and need neither a GPU nor tokens:

```
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pip install -e . && pytest -q
```

## Documentation

| Document | File |
|---|---|
| Project proposal | [docs/01](docs/01-project-proposal.md) |
| Evidence of relevance | [docs/02](docs/02-evidence-of-relevance.md) |
| Literature review and references | [docs/03](docs/03-literature-review.md) |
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

## Repository structure

```
docs/        documentation listed above
diagrams/    Mermaid sources (*.mmd) and PNG exports
prototype/   early mock-ups
agent/       the application
  src/leadagent/   channels/, core/, retrieval/, llm/, crm/, db/, jobs/, eval/
  tests/           automatic tests
  migrations/      database schema (Alembic)
  config/          business rules (YAML); profiles/ has ready sets for several businesses
  data/kb_demo/    demo knowledge base (no real customer data)
  eval/            evaluation dialogues and experiment configurations
  deploy/          installation, client stacks, backup
  RUNBOOK.md       step-by-step guide for the server (in Russian)
```

## Status and releases

| Tag | Content |
|---|---|
| `prob-period-1` | Analysis and design (October 2026) |
| `pre-defense-2` | Planned: core functionality, evaluation on a new held-out set |
| `final-pre-defense` | Planned |

## Working conventions

- Every work item is a YouTrack task `DIP-<n>`; branch `DIP-<n>-<slug>`; commit `DIP-<n>: <what changed>`.
- Changes go through a pull request that references the task and states how the work was checked.
- Secrets and personal data are never committed; only `agent/.env.example` with placeholders.
