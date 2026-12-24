# 12. Deployment (administrator guide)

This guide deploys the system in configuration H2 (section 5.4): services on the home server, the LLM on a GPU node. A single machine with a GPU of at least 8 GB can run both parts; then `LLM_BASE_URL` points to `localhost`.

## 12.1 Requirements

| Item | Home server | GPU node |
|---|---|---|
| OS | Ubuntu 24.04 LTS or newer | Ubuntu, Windows 11 or macOS (Apple Silicon) |
| CPU / RAM | 4 cores, 16 GB | any recent, 16 GB or more |
| GPU | optional (4 GB is enough for embeddings) | 8 GB VRAM for a 7–9B model in 4-bit |
| Disk | SSD with 30 GB free | SSD with 20 GB free for model files |
| Software | Docker Engine with Compose, NVIDIA driver (if GPU), Ollama, git | Ollama, NVIDIA driver |
| Network | Internet for Telegram and Bitrix24; Tailscale for remote admin | same local network or Tailscale |

## 12.2 Steps on the home server

1. Install Docker Engine and the Compose plugin, NVIDIA driver (if a GPU is present) and Ollama.
2. Clone the repository and create the configuration:
   ```
   git clone https://github.com/Wolfenste1n/diploma-Madiyar.git
   cd diploma-Madiyar
   cp config/.env.example .env
   ```
3. Fill in `.env` (all variables are listed in [docs/13](13-interfaces-and-api.md#133-configuration)). Never commit this file.
4. Pull the embedding model: `ollama pull bge-m3`.
5. Start the services: `docker compose up -d`. Check: `docker compose ps` shows app, worker, postgres, redis and qdrant as running.
6. Create the database schema: `docker compose exec app python -m migrations.apply`.
7. Load the demo knowledge base: `docker compose exec app python -m retrieval.ingest data/kb_demo/`. The command prints the number of chunks and the result of the smoke test.
8. Health check: `curl http://localhost:8000/health` returns `{"status":"ok"}` with the status of PostgreSQL, Redis, Qdrant and the LLM.

## 12.3 Steps on the GPU node

1. Install Ollama and pull the model chosen in experiment E1: `ollama pull <MODEL_NAME>`. Record the model digest from `ollama list` in `.env` as `MODEL_DIGEST`.
2. Let Ollama listen on the local network: set `OLLAMA_HOST=0.0.0.0:11434` for the Ollama service.
3. Allow port 11434 only from the home server address or the Tailscale network in the firewall. Never forward this port on the router.
4. On the home server, set `LLM_BASE_URL=http://<gpu-node-address>:11434` and restart: `docker compose restart app worker`.

## 12.4 Telegram

1. Create a bot with @BotFather and put the token into `TELEGRAM_BOT_TOKEN`.
2. The worker uses long polling, so no public address is needed.
3. Send a message to the bot; the reply and a new row in `conversation` confirm the setup.

## 12.5 Bitrix24

1. In Bitrix24 create an inbound webhook with the `crm` scope and put the URL into `BITRIX24_WEBHOOK_URL`.
2. For tests set `CRM_ADAPTER=mock`; for the pilot `CRM_ADAPTER=bitrix24`.

## 12.6 Backups and restore

- A systemd timer runs `scripts/backup.sh` daily: `pg_dump` of PostgreSQL and a Qdrant snapshot are copied to the HDD; the last 14 copies are kept.
- Restore: `scripts/restore.sh <date>`; the restore is tested once per month.

## 12.7 Running the tests and the evaluation

```
docker compose exec app pytest                      # unit and integration tests
docker compose exec app pytest tests/e2e            # scripted dialogues
docker compose exec app python -m eval.run --config eval/configs/local.yaml
```

The evaluation writes results to `eval/results/<run-id>/` with the full configuration of the run.

## 12.8 Troubleshooting

| Symptom | Check |
|---|---|
| `/health` shows `llm: down` | GPU node is on; `curl $LLM_BASE_URL/api/tags` from the home server; firewall rule |
| Replies are slow | `ollama ps` on the GPU node shows 100% GPU; if not, the model does not fit in VRAM |
| Bot does not answer | `docker compose logs worker`; token in `.env`; only one polling process per bot |
| Lead not in Bitrix24 | table `crm_sync` (`status`, `last_error`); webhook URL and scope |

## 12.9 Maintenance

The server is updated in a quiet hour, always after a backup. The step-by-step procedure is in `agent/RUNBOOK.md`, section 11.

| Date | What was done | Result |
|---|---|---|
| 21.12.2026 | System packages, NVIDIA driver 595 → 620.73.04, Ollama 0.40.14 → 0.40.25, monitoring images. Images of PostgreSQL, Redis and Qdrant unchanged | After the reboot all containers run, no failed services, `/health` is ok; qwen2.5:3b is 100% on the GPU, about 74 tokens/s in a single short request |

Lessons:

- The Ollama installer overwrites `ollama.service`; own settings are kept only in the drop-in directory `ollama.service.d/`.
- After a reboot Ollama could start before the NVIDIA driver and run on the CPU (replies took 11–24 s instead of about 8 s). The drop-in now waits for the driver (`agent/deploy/ollama-override.conf`).
