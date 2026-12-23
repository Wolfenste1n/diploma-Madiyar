# 14. External dependencies and licences

Versions are pinned in `requirements.txt` and `docker-compose.yml`; this table is updated with every release tag. Licences were taken from the projects' own repositories or model cards.

## 14.1 Software

| Component | Role | Licence |
|---|---|---|
| Python 3.12 | Language | PSF License |
| FastAPI | HTTP API | MIT |
| Uvicorn | ASGI server | BSD-3-Clause |
| Pydantic | Schemas and validation | MIT |
| httpx | HTTP client (Ollama, Bitrix24, Telegram) | BSD-3-Clause |
| psycopg 3 | PostgreSQL driver | LGPL-3.0 (used as a library without changes) |
| qdrant-client | Vector store client | Apache-2.0 |
| pytest | Tests | MIT |
| PostgreSQL 16 | Database | PostgreSQL License |
| Redis 8 | Job queue | Tri-licence: RSALv2, SSPLv1 or AGPLv3. Used unmodified on own server; Valkey (BSD-3-Clause) is a drop-in replacement if needed |
| Qdrant | Vector store | Apache-2.0 |
| Ollama | Local model server | MIT |
| Docker Engine and Compose | Containers | Apache-2.0 |
| Tailscale client | Admin access | BSD-3-Clause (client); service under Tailscale terms |

## 14.2 Models

| Model | Role | Licence |
|---|---|---|
| bge-m3 (BAAI) | Embeddings | MIT |
| qwen2.5:3b (digest 357c53fb659c) | Main LLM of the prototype | Qwen Research License: research and evaluation only, no commercial use. Must be replaced before a commercial launch |
| qwen3.5:4b (digest d8b0f5e9760c) | Candidate for the pilot release (section 5.3) | Apache-2.0 |
| Hosted reference model | Evaluation only (R1) | Provider terms of service; receives only synthetic data |

## 14.3 External services

| Service | Use | Terms |
|---|---|---|
| Telegram Bot API | Channel | Telegram Bot API terms |
| WhatsApp Cloud API | Channel (iteration 2) | Meta WhatsApp Business terms, messaging policy, 24-hour window |
| Bitrix24 | CRM | Client's Bitrix24 subscription; REST API terms |

## 14.4 Own code

Own code in this repository is published under the MIT licence unless the university or the client requires otherwise. Code taken from other sources is marked in the file header with its origin and licence.
