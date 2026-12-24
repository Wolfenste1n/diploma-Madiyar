# 14. External dependencies and licences

Python packages are pinned in `agent/requirements.txt`; container images are set in `agent/docker-compose.yml` (Qdrant by an exact version, PostgreSQL and Redis by the major version, cloudflared by `latest`, it is used only for the optional WhatsApp tunnel). This table is updated with every release tag. Licences were taken from the projects' own repositories or model cards.

## 14.1 Software

| Component | Role | Licence |
|---|---|---|
| Python 3.12 | Language | PSF License |
| FastAPI | HTTP API | MIT |
| Uvicorn | ASGI server | BSD-3-Clause |
| Pydantic | Schemas and validation | MIT |
| httpx | HTTP client (Ollama, Bitrix24, Telegram) | BSD-3-Clause |
| SQLAlchemy, Alembic | Database access and migrations | MIT |
| asyncpg | PostgreSQL driver | Apache-2.0 |
| aiosqlite | SQLite driver for tests and a laptop | MIT |
| redis-py | Redis client | MIT |
| PyYAML | Configuration files | MIT |
| openpyxl | Price lists in xlsx | MIT |
| pydantic-settings | Settings from environment variables | MIT |
| qdrant-client | Vector store client | Apache-2.0 |
| pytest, respx, fakeredis, ruff, mypy | Tests and static checks (not in the image) | MIT; respx and fakeredis BSD-3-Clause |
| PostgreSQL 16 | Database | PostgreSQL License |
| Redis 7 (image `redis:7-alpine`) | Job queue | From 7.4: RSALv2 or SSPLv1 (up to 7.2 BSD-3-Clause). Used unmodified on own server; Valkey (BSD-3-Clause) is a replacement if needed |
| Qdrant | Vector store | Apache-2.0 |
| Ollama | Local model server | MIT |
| Docker Engine and Compose | Containers | Apache-2.0 |
| Tailscale client | Admin access | BSD-3-Clause (client); service under Tailscale terms |

## 14.2 Models

| Model | Role | Licence |
|---|---|---|
| bge-m3 (BAAI) | Embeddings | MIT |
| qwen3.5:4b (digest d8b0f5e9760c) | Working LLM since 23 December 2026 | Apache-2.0 |
| qwen2.5:3b (digest 357c53fb659c) | LLM of the prototype until 23 December 2026; results of 12–21 December | Qwen Research License: research and evaluation only, no commercial use |
| qwen3:4b (digest 359d7dd4bcda) | Comparison only (E1) | Apache-2.0 |
| gemma3:4b | Comparison only (E1) | Gemma Terms of Use |
| Hosted reference model | Planned, evaluation only (R1); not used yet | Provider terms of service; receives only synthetic data |

## 14.3 External services

| Service | Use | Terms |
|---|---|---|
| Telegram Bot API | Channel | Telegram Bot API terms |
| WhatsApp Cloud API | Channel (iteration 2) | Meta WhatsApp Business terms, messaging policy, 24-hour window |
| Bitrix24 | CRM | Client's Bitrix24 subscription; REST API terms |

## 14.4 Own code

Own code in this repository is published under the MIT licence (file `LICENSE`) unless the university or the client requires otherwise. Code taken from other sources is marked in the file header with its origin and licence.

The papers in `papers/` belong to their authors and publishers; the sources are listed in `papers/README.md`. The MIT licence does not cover them.
