# 14. External dependencies and licences

Python packages are pinned in `agent/requirements.txt`; container images are set in `agent/docker-compose.yml` and `agent/Dockerfile`: Qdrant and cloudflared by an exact version, PostgreSQL, Redis and Python by the major or minor version. Packages that these packages need themselves are not pinned. This table is updated with every release tag. Licences were taken from the projects' own repositories or model cards.

## 14.1 Software

| Component | Version | Role | Licence |
|---|---|---|---|
| Python (image `python:3.12-slim`) | 3.12 | Language | PSF License |
| FastAPI | 0.166.0 | HTTP API | MIT |
| Uvicorn | 0.54.0 | ASGI server | BSD-3-Clause |
| Pydantic | 2.13.5 | Schemas and validation | MIT |
| pydantic-settings | 2.16.4 | Settings from environment variables | MIT |
| httpx | 0.29.0 | HTTP client (Ollama, Bitrix24, Telegram, WhatsApp) | BSD-3-Clause |
| SQLAlchemy | 2.0.59 | Database access | MIT |
| Alembic | 1.20.1 | Database migrations | MIT |
| asyncpg | 0.32.0 | PostgreSQL driver | Apache-2.0 |
| aiosqlite | 0.22.1 | SQLite driver for tests, the evaluation and a laptop | MIT |
| redis-py | 7.4.1 | Redis client | MIT |
| qdrant-client | 1.21.0 | Vector store client | Apache-2.0 |
| PyYAML | 6.0.3 | Configuration files | MIT |
| openpyxl | 3.1.5 | Price lists in xlsx | MIT |
| pytest 9.1.1, ruff 0.17.6, mypy 2.3.1 | see left | Tests and static checks (not in the image) | MIT |
| pytest-asyncio 1.5.0, types-PyYAML 6.0.12 | see left | Tests and static checks (not in the image) | Apache-2.0 |
| respx 0.23.1, fakeredis 2.41.0 | see left | Fake HTTP and Redis for tests (not in the image) | BSD-3-Clause |
| PostgreSQL (image `postgres:16.16-alpine`) | 16.16 | Database | PostgreSQL License |
| Redis (image `redis:7.4.12-bookworm`) | 7.4.12 | Job queue and locks | From 7.4: RSALv2 or SSPLv1 (up to 7.2 BSD-3-Clause). Used unmodified on own server; Valkey (BSD-3-Clause) is a replacement if needed |
| Qdrant (image `qdrant/qdrant`) | v1.21.0 | Vector store | Apache-2.0 |
| cloudflared (image `cloudflare/cloudflared`) | 2026.12.2 | Optional tunnel for the WhatsApp webhook | Apache-2.0; the service under Cloudflare terms |
| Ollama | 0.40.25 on the server (docs/12) | Local model server | MIT |
| Docker Engine and Compose | current packages of the server | Containers | Apache-2.0 |
| Tailscale client | current package of the server | Admin access | BSD-3-Clause (client); service under Tailscale terms |
| Mermaid | 11.17.2 | Pictures of the diagrams in `diagrams/` (not a part of the system) | MIT |

The lowest allowed versions are in `agent/pyproject.toml`; the image and the tests use the exact versions of `agent/requirements.txt` and `agent/requirements-dev.txt`.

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
| Bitrix24 | CRM | Demo portal during the development, later the client's own subscription; REST API terms |
| Cloudflare Tunnel | Optional public address for the WhatsApp webhook | Cloudflare terms |
| Tailscale | Admin access to the server | Tailscale terms |

## 14.4 Own code

Own code in this repository is published under the MIT licence (file `LICENSE`) unless the university or the client requires otherwise. Code taken from other sources is marked in the file header with its origin and licence.

The papers in `papers/` belong to their authors and publishers; the sources are listed in `papers/README.md`. The MIT licence does not cover them.
