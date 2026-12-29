# 12. Deployment (administrator guide)

This guide deploys the system on one machine (option H1, section 5.4): the services in Docker Compose, the language model in Ollama on the same host. The detailed step-by-step guide is [agent/RUNBOOK.md](../agent/RUNBOOK.md); this section is the short version. All commands are run in the folder `agent/`.

## 12.1 Requirements

| Item | Home server | Gaming PC (optional, comparison runs) |
|---|---|---|
| OS | Ubuntu 22.04 LTS or newer, as in `server_setup.sh` (checked only on 26.04) | Ubuntu, Windows 11 or macOS (Apple Silicon) |
| CPU / RAM | 4 cores, 16 GB | any recent, 16 GB or more |
| GPU | NVIDIA with 4 GB for a 4B model in 4-bit | 8 GB for a 7–9B model in 4-bit |
| Disk | SSD with 30 GB free | SSD with 20 GB free for model files |
| Software | Docker Engine with Compose, NVIDIA driver, Ollama, git | Ollama, NVIDIA driver |
| Network | Internet for Telegram and Bitrix24; Tailscale for remote admin | same local network or Tailscale |

Without a GPU the system starts too, but a reply takes much longer; this was not measured. The limit of one answer is 30 s (`LLM_TIMEOUT_S`); after it the customer is told that the manager will answer.

## 12.2 Steps on the server

1. Clone the repository and go to the application: `git clone https://github.com/Wolfenste1n/diploma-Madiyar.git && cd diploma-Madiyar/agent`.
2. Install Docker, Ollama and the models: `bash deploy/server_setup.sh` (what it changes on the machine is listed below). If Docker was missing, the script installs it and stops: log out, log in and start it again. At the end it creates `.env` with random passwords. By hand: `cp .env.example .env`, set `ADMIN_TOKEN` (at least 16 characters, otherwise the API does not start: `openssl rand -hex 24`) and `POSTGRES_PASSWORD`, then `ollama pull bge-m3` and `ollama pull qwen3.5:4b`. Ollama must accept connections from the containers: copy `deploy/ollama-override.conf` as its header says, otherwise `/health` shows `llm: down`. Never commit `.env`; the variables are listed in [docs/13](13-interfaces-and-api.md#133-configuration).
3. Put a price list and an FAQ into `kb/` (format in `kb/README.md`). For a demonstration: `cp data/kb_demo/* kb/`.
4. Start the services: `docker compose up -d --build`. The service `migrate` creates the database schema and stops. Check: `docker compose ps` shows `api`, `worker`, `postgres`, `redis` and `qdrant` as running.
5. Load the knowledge base: `docker compose run --rm api leadagent ingest /app/kb`. The command prints the number of products and FAQ answers and the errors with line numbers.
6. Check: `docker compose run --rm api leadagent check` and `bash deploy/smoke_test.sh`. `curl http://127.0.0.1:8000/health` returns `"status": "ok"` with the status of the database, the queue, the model and the knowledge base. The overall status does not depend on the knowledge base, so look at `knowledge_base` separately: `empty` means that step 5 was not done.

**What `server_setup.sh` changes on the machine.** Read this before you run it on a computer that has other services.

- It stops if the NVIDIA driver is missing, and installs Docker and Ollama if they are missing.
- It writes `/etc/systemd/system/ollama.service.d/override.conf` and restarts Ollama. Other settings that were in this file are kept next to it as `override.conf.bak-<date>`.
- If `ufw` is installed, it adds rules: SSH is allowed, port 11434 is open only for the Docker networks. It does **not** turn the firewall on. Turn it on yourself with `sudo ufw enable` after the ports of your other services are allowed; until then the rules have no effect and port 11434 is reachable from the local network.

**Port 8000 is taken, or a second copy on the same machine.** Set these values in `.env` before step 4:

| Setting | Why |
|---|---|
| `API_PORT=8010` | A free port on the server. `smoke_test.sh` reads it from the same file |
| `COMPOSE_PROJECT_NAME=leadagent-test` | Without it two clones have the same project name `agent`, that is the same containers and the same database |

The image is called `leadagent:latest` unless `IMAGE_TAG` is set in `.env`. With the same tag a build in the second copy replaces the image of the first one at its next start, so give a test copy on the server of a working bot its own tag, for example `IMAGE_TAG=test`.

Several clients on one server: `bash deploy/new_client.sh <name> <profile>`, then every command goes through `bash deploy/client.sh <name> …`. Each client has its own containers, image tag, database and settings in `clients/<name>/`, which is not in git. A client made before 29 December 2026 has no `IMAGE_TAG` and keeps using `leadagent:latest`.

## 12.3 A model on another computer (optional)

1. Install Ollama there, pull the model, let Ollama listen on the local network (`OLLAMA_HOST=0.0.0.0:11434`).
2. Allow port 11434 only from the server or the Tailscale network. Never forward this port on the router.
3. On the server set `LLM_BASE_URL=http://<address>:11434` and restart: `docker compose up -d`.

## 12.4 Telegram

1. Create a bot with @BotFather and put the token into `TELEGRAM_BOT_TOKEN`.
2. Start the poller: `docker compose --profile telegram up -d`. It uses long polling, so no public address is needed.
3. The manager writes to the bot; his chat id from `docker compose logs telegram` goes into `MANAGER_TELEGRAM_CHAT_ID`. Or set `MANAGER_LOGIN_CODE` (at least 8 characters), then the manager sends `/login <code>`.
4. Send a message from another account; the reply and `/chats` in the manager's chat confirm the setup.

## 12.5 Bitrix24

1. In Bitrix24 create an inbound webhook with the scopes `crm` and `im` and put the URL into `BITRIX24_WEBHOOK_URL`.
2. For tests set `CRM_ADAPTER=mock`; for the pilot `CRM_ADAPTER=bitrix24`. If the portal works without leads (Simple CRM mode), set `BITRIX24_ENTITY=deal` or `auto`.
3. Prepare the portal once: `docker compose run --rm api leadagent bitrix-setup` (for a client stack `bash deploy/client.sh <client> run --rm api leadagent bitrix-setup`). It creates the fields of the request, names the stages of the default pipeline and sets one layout of the deal card for everybody. The webhook needs the rights of an administrator for this step. On a portal where the client already works with his own pipeline add `--keep-stages`.

## 12.6 Backups and restore

- `bash deploy/backup.sh` saves the database with `pg_dump` into `~/leadagent-backups` (or `BACKUP_DIR`) and deletes copies older than 14 days; for a client stack: `bash deploy/backup.sh <client>`. The line for cron is in the file.
- The knowledge base is not copied: it is loaded again from `kb/` with `leadagent ingest`. Copies of `kb/`, `config/` and `.env` are kept separately by the administrator.
- Restore: stop `api`, `worker` and `telegram`, then `docker compose exec -T postgres pg_restore -U leadagent -d leadagent --clean --if-exists < FILE.dump` and start them again. A restore on a test database is test case TC-23 (docs/16).

## 12.7 Running the tests and the evaluation

The tests are not part of the image. They run on any computer with Python 3.12 or newer:

```
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pip install -e .
pytest -q
ruff check src tests && mypy src
```

The evaluation needs Ollama, except the configurations `oracle` and `b1`:

```
leadagent eval eval/configs/rukus_agent_qwen35.yaml
leadagent eval eval/configs/rukus_b1.yaml        # the script, without a model
python -m leadagent.eval.run --compare eval/results/rukus_agent_qwen35 eval/results/rukus_b1
```

Results are written to `eval/results/<name>/` with the full configuration of the run; an earlier result with the same name is kept under a name with its date.

## 12.8 Troubleshooting

| Symptom | Check |
|---|---|
| The API stops with `set ADMIN_TOKEN` | The token in `.env` is shorter than 16 characters |
| `/health` shows `llm: down` | Ollama is running; `curl $LLM_BASE_URL/api/tags`; firewall rule |
| Replies are slow | `ollama ps` shows 100% GPU; if not, the model does not fit in VRAM |
| Bot does not answer | `docker compose logs telegram worker`; token in `.env`; only one polling process per bot |
| Lead not in Bitrix24 | table `crm_sync` (`status`, `last_error`, `next_try_at`); webhook URL and scope. `status = manager` means that a person took the card over and the agent does not write to it |

## 12.9 Maintenance

The server is updated in a quiet hour, always after a backup. The step-by-step procedure is in `agent/RUNBOOK.md`. An update of the application itself is section 12.10.

| Date | What was done | Result |
|---|---|---|
| 21.12.2026 | System packages, NVIDIA driver 595 → 620.73.04, Ollama 0.40.14 → 0.40.25, monitoring images. Images of PostgreSQL, Redis and Qdrant unchanged | After the reboot all containers run, no failed services, `/health` is ok; qwen2.5:3b is 100% on the GPU, about 74 tokens/s in a single short request |
| 23.12.2026 | The bot moved from qwen2.5:3b to qwen3.5:4b (8k context, all layers on the GPU, reasoning off) | `/health` is ok, five test dialogues through `/chat` finished as expected |
| 24–25.12.2026 | Updates of the application by section 12.10, the last one on 25 December at 09:05 with the code of DIP-42 to DIP-48 | `/health` is ok; an image and a copy of the database are kept for every step |

Lessons:

- The Ollama installer overwrites `ollama.service`; own settings are kept only in the drop-in directory `ollama.service.d/`.
- After a reboot Ollama could start before the NVIDIA driver and run on the CPU (replies took 11–24 s instead of about 8 s). The drop-in now waits for the driver (`agent/deploy/ollama-override.conf`).

## 12.10 Release, update, rollback

A **release** is a tag in git (`readiness-1` is the next one) with an entry in [CHANGELOG.md](../CHANGELOG.md). An **update** is the replacement of the running version on the server. `<client>` is the name of the stack; for a single installation use `docker compose` instead of `bash deploy/client.sh <client>`.

### Release

1. All pull requests of the release are merged. The workflow `tests` in GitHub Actions is green on `main` (`ruff`, `mypy`, `pytest` on SQLite and on PostgreSQL with Redis, `pip-audit`, build of the image).
2. If the dialogue rules changed: the development dialogues are run with the working model and the replies are read.
3. The version in `agent/pyproject.toml` and the section "Unreleased" of the changelog are updated in a pull request.
4. `git tag -a readiness-1 -m "..."` on the merge commit, then `git push origin readiness-1`.
5. The version is installed from a new clone by section 12.2 and the smoke test passes.

No release after `prob-period-1` exists yet. On 26 December 2026 the working bot runs the code of `main` (merge of #81). Before the tag the server is updated from `main` again, so that the tag and the running version are the same.

### Update

1. Save the image, the code with the settings and the database. The copies contain the settings of the client, so they are readable only by the administrator and never go to git.

```
T=$(date +%Y%m%d-%H%M); B=~/leadagent-backups; mkdir -p $B
docker tag leadagent:latest leadagent:before-$T
tar czf $B/code-$T.tgz src migrations deploy clients requirements.txt pyproject.toml Dockerfile docker-compose.yml
# a single installation without clients/: replace "clients" with ".env config kb"
chmod 600 $B/code-$T.tgz
bash deploy/client.sh <client> exec -T postgres pg_dump -U leadagent -d leadagent --format=custom > $B/db-$T.dump
ls -l $B/db-$T.dump        # stop here if the file is empty
```

2. Get the new code: `git fetch --tags && git checkout <tag>`. Compare the settings of the client with the new profile and add the new keys (docs/13).
3. Build and start: `bash deploy/client.sh <client> --profile telegram up -d --build`. The service `migrate` applies the new migrations before the bot starts.
4. Check: `curl http://127.0.0.1:<API_PORT>/health` returns `"status":"ok"`; `bash deploy/client.sh <client> logs --since 5m migrate worker telegram` has no errors; one test message gets a reply and its card is in the CRM.

Messages that arrive in Telegram during the restart are kept by Telegram and are answered after the start.

**New images of the databases** are tried on copies of the data first (example: `agent/docs/results/checks-26-12/`). PostgreSQL stays within version 16 and on Alpine. If Qdrant has to go back to an older version, its volume may be unreadable for it: the knowledge base is then built again from the files of the client with `leadagent ingest`.

### Rollback

Used when the check fails or when the replies became worse.

1. Stop the services that write: `bash deploy/client.sh <client> --profile telegram stop api worker telegram`.
2. If the update added a migration, undo it while the new code is still in place. Example for a return to the state before `0003`:

```
bash deploy/client.sh <client> run --rm --no-deps api python -c "from leadagent.db.migrate import downgrade; downgrade('0002')"
```

3. Return the code with the settings and the image: `tar xzf $B/code-$T.tgz` and `docker tag leadagent:before-$T leadagent:latest`. Remove the files of the new migration from `migrations/versions/`.
4. Only if the data are damaged: restore the database (section 12.6). **Requests that came after the update are lost in this case**, so without a reason this step is left out.
5. Start without a build: `bash deploy/client.sh <client> --profile telegram up -d`, then check as after an update.

**State of the check.** The update was carried out on the working server ten times with a saved image on 24 and 25 December. The rollback was rehearsed on 25 December: the previous code, settings and image were back and `/health` was ok after 17 seconds, then the new version was installed again. The database was not changed back in this rehearsal; the restore of a copy is TC-23. The rehearsal was preceded by one correction: the script would have undone a migration that the previous version needs too.
