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

Pilot domain: plumbing and heating supplies (Altay Santeh Opt, Astana).

## Functionality

- Text dialogues in Telegram (WhatsApp in iteration 2), Russian first.
- Questions only for missing lead fields; answers about products, prices and stock only from the client's knowledge base.
- Lead card as validated JSON; one Bitrix24 lead per chat, no duplicates.
- Handoff to a manager on request, complaint, low confidence or errors.
- Traces of every model call and an evaluation harness with baselines.

## Architecture in short

Local open-weight LLM in Ollama, retrieval with bge-m3 and Qdrant, Python and FastAPI, PostgreSQL, Redis queue, Telegram Bot API, WhatsApp Cloud API, Bitrix24 REST API. No customer data goes to external AI services; a hosted model is used only as a reference in the evaluation on synthetic data. Details: [docs/05](docs/05-technology-comparison.md), [docs/07](docs/07-architecture-and-diagrams.md).

## Quick start

Full instructions: [docs/12-deployment.md](docs/12-deployment.md).

```
git clone https://github.com/Wolfenste1n/diploma-Madiyar.git
cd diploma-Madiyar
cp config/.env.example .env        # fill in tokens and LLM_BASE_URL
docker compose up -d               # app, workers, PostgreSQL, Redis, Qdrant
ollama pull bge-m3 && ollama pull <MODEL_NAME>
docker compose exec app python -m retrieval.ingest data/kb_demo/
docker compose exec app pytest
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

## Repository structure

```
docs/        documentation listed above
diagrams/    Mermaid sources (*.mmd) and PNG exports
src/         application code: channels/, core/, retrieval/, llm/, crm/, eval/, jobs/
tests/       unit, integration and end-to-end tests, test data
migrations/  database schema
config/      .env.example with placeholder values only
data/        demo knowledge base (no real customer data)
```

## Status and releases

| Tag | Content |
|---|---|
| `prob-period-1` | Analysis and design (October 2026) |
| `readiness-1` | Planned: core functionality and intermediate demo (December 2026 – January 2027) |
| `pre-defense-2`, `final` | Planned |

## Working conventions

- Every work item is a YouTrack task `DIP-<n>`; branch `DIP-<n>-<slug>`; commit `DIP-<n>: <what changed>`.
- Changes go through a pull request that references the task and states how the work was checked.
- Secrets and personal data are never committed; only `config/.env.example` with placeholders.
