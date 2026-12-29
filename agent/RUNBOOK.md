# RUNBOOK: start on the home server

Server: Ubuntu, Ryzen 5 2600, 16 GB RAM, GTX 1650 Super 4 GB.
The model and the embeddings run in Ollama directly on the server (not in Docker), everything else runs in Docker Compose.
The gaming PC with an RTX 3070 is used only for comparing models and for measurements (section 12).

---

## 0. What is needed

- access to the server by SSH, and sudo;
- a token of a Telegram bot (@BotFather);
- for WhatsApp: an application in Meta for Developers and a free Cloudflare account (for an HTTPS address);
- for Bitrix24: administrator rights on the portal, to create an inbound webhook.

Everything except the first item can be added later: without tokens the agent works through the test chat.

## 1. Preparing Ubuntu

```bash
nvidia-smi                      # must show GTX 1650 SUPER and 4096 MiB
# if there is no such command:
sudo ubuntu-drivers install && sudo reboot
```

A graphical desktop takes 200–400 MB of video memory. On a server it is better to switch it off:

```bash
sudo systemctl set-default multi-user.target && sudo reboot
# to switch it on again: sudo systemctl set-default graphical.target
```

After the reboot `nvidia-smi` must show almost 0 MiB of used memory.

### Ports

The stack does not open the ports of Postgres, Redis and Qdrant to the outside. The port of the API is 8000 by default; check that it is free:

```bash
docker ps --format '{{.Names}}\t{{.Ports}}'
ss -ltnp | grep -E ':8000|:11434' || echo "ports are free"
```

If 8000 is taken, set another `API_PORT` in `.env`.

Two copies of the project on one machine get the same Compose project name and the same image name `leadagent:latest`. For a second copy set `COMPOSE_PROJECT_NAME` and `IMAGE_TAG` in its `.env`; without its own `IMAGE_TAG` a build with `--build` in one copy replaces the image of the other at its next start. `deploy/new_client.sh` sets both.

## 2. Copying the project to the server

On the server:

```bash
git clone https://github.com/Wolfenste1n/diploma-Madiyar.git
cd diploma-Madiyar/agent
```

All commands below are started from this folder.

## 3. Installation (once)

```bash
bash deploy/server_setup.sh
```

**Before the start:** the script changes the system. It replaces `/etc/systemd/system/ollama.service.d/override.conf` (an earlier different file is copied first) and adds rules to the firewall `ufw`. It does not switch the firewall on: allow the ports of your other services first, then run `sudo ufw enable` yourself. Until then port 11434 is not closed by the firewall.

The script checks the driver, installs Docker and Ollama, puts the settings of Ollama for 4 GB in place (`deploy/ollama-override.conf`: one model on the GPU, embeddings on the CPU, flash attention, KV cache of 8 bits), adds firewall rules that close port 11434 from the outside network, downloads the model and `bge-m3`, and creates `.env` with random passwords.
If the script asks you to log in again after the installation of Docker, log out, log in and start it once more.

## 4. Settings in `.env`

```bash
nano .env
```

The minimum for the first start is already filled in by the script (`ADMIN_TOKEN`, `POSTGRES_PASSWORD`, `MODEL_NAME`).
The rest is added when the channels are connected (sections 7–9).

## 5. Start

```bash
docker compose up -d --build
docker compose ps                                    # api: healthy, migrate: exited (0)
cp data/kb_demo/* kb/                                # demo price list (the folder kb/ is empty in the repository); for a client, his files
docker compose run --rm api leadagent ingest /app/kb # load the price list and the FAQ
docker compose run --rm api leadagent check          # model, embeddings, knowledge base, CRM
bash deploy/smoke_test.sh                            # test message to the agent
```

The test chat opens only on the server itself. From a Mac, through an SSH tunnel:

```bash
ssh -L 8000:127.0.0.1:8000 USER@SERVER
# in the browser: http://127.0.0.1:8000  (paste ADMIN_TOKEN from .env)
```

The first reply after the start can take 10–20 seconds (the model is loaded into the video memory), then it is faster.

## 6. Model for the GTX 1650 Super

4 GB hold models of about 3–4 billion parameters with 4-bit quantization. 7–8B do not fit completely: a part of the layers goes to the CPU and the reply becomes several times slower.

| Size | Memory with a 4k context, about | On the 1650 Super |
|---|---|---|
| 1.5B Q4 | 1.2–1.5 GB | fast, but the quality is weak |
| 3B Q4 | 2.2–2.8 GB | fits with a reserve |
| 4B Q4 | 3.0–3.6 GB | working choice (qwen3.5:4b), needs `LLM_NUM_GPU=99` |
| 7–8B Q4 | 5–6 GB | does not fit, only on the 3070 |

The working model since 23 December 2026 is `qwen3.5:4b`, with these settings in `.env`: `NUM_CTX=8192`, `LLM_NUM_GPU=99`, `LLM_THINK=false`.
The numbers in the table are approximate; a measurement gives the exact ones:

```bash
ollama pull llama3.2:3b          # candidates: check the exact tags at ollama.com/library
python3 scripts/bench_ollama.py --models qwen3.5:4b llama3.2:3b --runs 10 --unload
```

The scripts in `scripts/` need the packages of the project: activate the virtual environment first (`python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`).

Look at the column "On GPU" in the table: it must be 100%. If it is less, the model did not fit.

Important about licences: before the use with a real client check the licence of the chosen model on its page: `qwen3.5:4b` has Apache-2.0, while the licence of `qwen2.5:3b` is only for research, so it is not suitable for a client.

To change the model: `ollama pull <model>`, change `MODEL_NAME` in `.env`, `docker compose up -d`.
After the choice write the digest of the model into `MODEL_DIGEST` (it is shown by `leadagent check`), so that the results of the experiments belong to an exact version.

## 7. Telegram

1. In @BotFather: `/newbot`, get the token.
2. In `.env`: `TELEGRAM_BOT_TOKEN=...`
3. Start: `docker compose --profile telegram up -d`
4. Write something to the bot from the manager's account and look at its id:
   `docker compose logs telegram | grep chat_id`
5. In `.env`: `MANAGER_TELEGRAM_CHAT_ID=<id>`, then `docker compose --profile telegram up -d`
   Or set `MANAGER_LOGIN_CODE` (at least 8 characters, otherwise the login is switched off): the manager himself writes `/login <code>` to the bot. After three wrong codes within an hour the managers get a note; the same note comes after three requests with a wrong `ADMIN_TOKEN`.

These commands work from the manager's chat:

| Command | What it does |
|---|---|
| `/list` | chats that wait for the manager |
| `/r <code> <text>` | answer the customer in the name of the company |
| `/release <code>` | give the chat back to the agent |
| `/close <code>` | close the chat |
| `/chats`, `/chat <code>` | last dialogues; card and conversation |
| `/stop <code>`, `/continue <code>` | stop the agent in the chat and switch it on |
| `/delete <code>` | delete the dialogue and the data of the customer |
| `/managers`, `/kick <digits>` | who receives requests; remove a manager |

The code is the first 8 characters of the id of the dialogue; it is in every note, and all 8 are needed.

The commands of the customer are described in docs/17, section 17.5.

## 8. WhatsApp Cloud API

1. **HTTPS address.** In Cloudflare: Zero Trust → Networks → Tunnels → Create tunnel (cloudflared).
   Copy the token into `.env` (`CLOUDFLARE_TUNNEL_TOKEN`). In the settings of the tunnel add a Public hostname: your subdomain → Service `http://api:8000`. Start: `docker compose --profile tunnel up -d`.
   Check: `https://<subdomain>/health` opens in a browser.
   No ports have to be opened on the home router.
2. **Meta application.** developers.facebook.com → Create app → Business → add the product WhatsApp.
   The section API Setup shows the `Phone number ID` and a temporary token (24 hours). For permanent work create a System User in Business Settings and give it a token with the right `whatsapp_business_messaging`.
3. In `.env`:
   ```
   WHATSAPP_TOKEN=...
   WHATSAPP_PHONE_NUMBER_ID=...
   WHATSAPP_APP_SECRET=...      # App settings → Basic → App secret
   WHATSAPP_VERIFY_TOKEN=...    # any string
   ```
   `docker compose up -d`
4. **Webhook.** WhatsApp → Configuration → Callback URL: `https://<subdomain>/webhooks/whatsapp`, Verify token: the same as in `.env`. Press Verify, then subscribe to the field `messages`.
   If the number is connected together with the WhatsApp Business app (coexistence), subscribe to `smb_message_echoes` as well: when the manager answers a customer from the app on the phone, the agent stops answering in this chat and passes it to the manager.
5. The test number of Meta writes only to numbers that were added to the list of recipients. Real customers need an own number and a verified business.

Limit of WhatsApp: free text can be sent only within 24 hours after the last message of the customer. The agent sends the reminder after 22 hours; later it only marks the dialogue as silent.

The signatures of all incoming webhooks are checked with `WHATSAPP_APP_SECRET`; a request without the right signature is refused.

## 9. Bitrix24

1. On the portal: Приложения → Разработчикам → Другое → Входящий вебхук (Applications → For developers → Other → Inbound webhook).
   Rights: **CRM (crm)** and **Чат и уведомления (im)** (chat and notifications). Copy the URL of the form
   `https://portal.bitrix24.kz/rest/1/abc123.../`
2. Find the id of the responsible manager (Сотрудники, "Employees" → profile, the number in the address).
3. In `.env`:
   ```
   CRM_ADAPTER=bitrix24
   BITRIX24_WEBHOOK_URL=https://portal.bitrix24.kz/rest/1/abc123.../
   BITRIX24_MANAGER_USER_ID=1
   BITRIX24_SOURCE_ID=OTHER
   ```
   If you like, create custom fields of the lead (for example "Класс лида", "class of the lead") and name them in `BITRIX24_CUSTOM_FIELDS`.
4. `docker compose up -d && docker compose run --rm api leadagent check`: `crm_health` must be `ok`.
5. Go through a dialogue in the test chat up to the confirmation: a lead with a phone, a comment (the whole conversation) and a note to the manager appears in the CRM.

By default (`CRM_SYNC_MODE=progressive`) the lead appears in the CRM as soon as the customer has named a product or a phone, and it is updated after every message: fields, comment with the conversation and status.
Default statuses: the dialogue goes on → «В работе», "in progress" (`IN_PROCESS`); the request is confirmed → «Обработан», "processed" (`PROCESSED`). You can create your own stages of a lead (for example «Бот собирает данные», "the bot collects data", and «Нужен менеджер», "a manager is needed") and name them in `.env`:

```
BITRIX24_STATUS_MAP={"Collecting": "UC_BOT", "Confirming": "UC_BOT", "Handoff": "UC_MANAGER", "Done": "UC_READY"}
```

As soon as the manager has answered the customer or changed the card in Bitrix24 (a field, the stage, a comment), the agent does not write to this card any more: its status in the table `crm_sync` is `manager`. The note to the manager comes when the request is ready or a manager is needed. To get it as soon as the customer has named a product, set `notifications.first_note: true` in the YAML of the client; to get it without waiting for the morning, set `notifications.defer_outside_hours: false`.

If the portal works in the simple CRM mode (there are no leads, a request becomes a deal at once), set `BITRIX24_ENTITY=deal` or `auto` (the agent asks the portal once through `crm.settings.mode.get`). In the mode of deals the contact is found by the phone or created, the deal is in the first stage, and after the confirmation or the handoff it is in the second one (`BITRIX24_DEAL_STAGE_MAP` changes this).

**Look of the deal.** `docker compose run --rm api leadagent bitrix-setup` creates once the fields «Что нужно» (what is needed), «Объём» (amount), «Город» (city), «Срок» (deadline) and others, names the stages by the steps of the manager («Бот собирает заявку», "the bot collects the request"; «Заявка готова: позвонить», "the request is ready: call"; …) and gives everybody the same layout of the card. On a portal that is already in use add `--keep-stages`. After that the request is in the fields, the comment holds only the conversation, and a ready deal gets the task «Позвонить клиенту» ("call the customer") with a time. Without this command everything is written into the comment, as before.

Sending again does not create a double: the lead is found by `ORIGINATOR_ID` + `ORIGIN_ID`. If Bitrix24 is not available, the manager gets the note at once anyway (with the mark «В CRM пока не записано», "not written to the CRM yet"), and the card is sent again after 1, 2, 4 … 60 minutes, for about a week.

**New portal.** Change `BITRIX24_WEBHOOK_URL` and start the containers again. The agent tells the portals apart: for open dialogues the cards are created again in the new portal, the old numbers of deals are not used.

## 10. Several clients on one server

Every client is a separate set of containers with its own database, queue, knowledge base and tokens. Only Ollama with the model is shared. The data of the clients do not mix.

```bash
bash deploy/new_client.sh demo building_materials       # profile: technical_insulation, building_materials or plumbing_heating
nano clients/demo/config/qualification.yaml              # name of the company, messages, categories
cp ~/price.xlsx clients/demo/kb/                         # price list of the client (the demo files can be deleted)
nano clients/demo/.env                                   # tokens of Telegram/WhatsApp/Bitrix24
bash deploy/client.sh demo up -d --build
bash deploy/client.sh demo run --rm api leadagent ingest /app/kb
bash deploy/client.sh demo --profile telegram up -d
```

The script gives every client an own port of the API (8010, 8011, …). For WhatsApp every client has an own subdomain in Cloudflare Tunnel that points to his port (`http://localhost:8010`; for several clients one tunnel for the whole server is more convenient: `cloudflared service install <token>`).

The first message of every dialogue begins with the line «Вам отвечает виртуальный помощник …» ("a virtual assistant is answering you", `messages.ai_disclosure` in the YAML of the client). The text can be changed, but it should not be removed: the law of the Republic of Kazakhstan "On Artificial Intelligence" requires that the user is told that an automatic system answers him.

## 11. Daily work

| Task | Command |
|---|---|
| Logs of the agent | `docker compose logs -f worker` |
| Restart | `docker compose restart api worker` |
| Update the price list | put the files into `kb/`, then `docker compose run --rm api leadagent ingest /app/kb` |
| Metrics of the last 24 hours | `curl -s 127.0.0.1:8000/metrics -H "X-Admin-Token: $TOKEN"` |
| Dialogues with the manager | `curl -s '127.0.0.1:8000/conversations?state=Handoff' -H "X-Admin-Token: $TOKEN"` |
| Backup of the database | `bash deploy/backup.sh`, for a client `bash deploy/backup.sh <client>` (better in cron, an example is in the file) |
| Update the code | replace the files, then `docker compose up -d --build` (the migrations run by themselves) |
| Qualification rules | edit `config/qualification.yaml`, then `docker compose restart worker api telegram` |

If a new price list does not pass the check (no price, unknown column, the smoke test did not find the products), the loading is cancelled and the old version goes on working. Errors are printed with the numbers of the lines.

Old texts of messages are deleted after 90 days (`RETENTION_DAYS`). The name, the phone and the personal fields of the request are erased a year after the last message of the customer (`PERSONAL_DATA_DAYS`, 0 means never); the class and the dates stay for statistics. The agent does not delete deals in Bitrix24.

### Updating the server

Do it when customers do not write: the bot is not available during the reboot.

1. Back up the databases and the settings; check that the files are there and not empty.
2. `sudo apt update && sudo apt full-upgrade`. When asked about configuration files, keep your own versions.
3. NVIDIA driver: `ubuntu-drivers devices`, install the recommended one. With Secure Boot switched on, signed modules `linux-modules-nvidia-…` for the current kernel are needed. Do not delete the old kernel before the check.
4. Ollama: save a copy of `/etc/systemd/system/ollama.service`, update, compare with the copy. The installer overwrites this file, but does not touch the folder `ollama.service.d/`, so own settings are kept only there.
5. Reboot and check:

| What | Command | Expected |
|---|---|---|
| Driver | `nvidia-smi` | the graphics card is visible |
| Model on the graphics card | `ollama ps` after the first reply of the bot | `100% GPU` |
| Services | `systemctl --failed` | empty |
| Containers | `docker ps` | all `Up`, those with a check are `healthy` |
| Bot | `curl -s 127.0.0.1:<port of the client>/health` | `status: ok` for the database, the queue, the model and the knowledge base |

Do not change the versions of the PostgreSQL and Qdrant images without need: a new major version of PostgreSQL requires moving the data.

## 12. Gaming PC with an RTX 3070 (comparison of models)

Nothing on this PC serves customers: only measurements and checks of larger models.

1. Install Ollama. Linux: as in section 3, with the file `deploy/ollama-override-3070.conf`.
   Windows: set the variables of this file in «Переменные среды» ("Environment variables") and start Ollama again.
2. `ollama pull qwen2.5:7b` (and other candidates of 7–9B), `ollama pull bge-m3`.
3. Find the address of the PC in the home network (for example `192.168.1.60`) and check from the server:
   `curl http://192.168.1.60:11434/api/version`
4. Start of the evaluation from the server or a Mac: put the address into `eval/configs/gpu_3070.yaml`, then
   `leadagent eval eval/configs/gpu_3070.yaml`
5. Measurement of the speed: `python3 scripts/bench_ollama.py --url http://192.168.1.60:11434 --models qwen2.5:7b`

Port 11434 of the gaming PC must be reachable only from the home network (do not forward it on the router).
If a 4B model on the 1650 Super turns out to be enough in quality and speed, everything stays on the server.

## 13. If something does not work

| Symptom | Reason and solution |
|---|---|
| `llm: down` in `/health` | Ollama does not run or cannot be reached from Docker: `systemctl status ollama`, check `OLLAMA_HOST=0.0.0.0` in the override and the ufw rule for 172.16.0.0/12 |
| A reply takes more than 30 seconds | the model did not fit into the video memory: `ollama ps` (the column PROCESSOR must be `100% GPU`); choose a smaller model or switch off the desktop |
| Replies became slow after a reboot of the server | Ollama started before the NVIDIA driver and runs on the CPU: `nvidia-smi`, then `sudo systemctl restart ollama` and `ollama ps` again; to prevent it, install the present `deploy/ollama-override.conf` (its `ExecStartPre` waits for the driver) |
| All replies are «Спасибо за сообщение! Менеджер ответит…» ("Thank you for the message! The manager will answer…") | the model is not available or answers more slowly than `LLM_TIMEOUT_S`; look at `docker compose logs worker` |
| `knowledge_base: empty` | there are no files in `kb/` or they are not loaded: put the price list and the FAQ there (or `cp data/kb_demo/* kb/`), then `leadagent ingest /app/kb` |
| Telegram is silent | `docker compose logs telegram`; check the token; the bot must not run anywhere else (for example, in an old prototype): Telegram gives the messages to one receiver only |
| WhatsApp: 401 bad signature | wrong `WHATSAPP_APP_SECRET` |
| WhatsApp: the reply does not go out, error 131047 | more than 24 hours since the last message of the customer |
| Bitrix24: `INVALID_CREDENTIALS` / `insufficient_scope` | wrong URL of the webhook, or the rights crm and im were not given |
| `migrate` ended with an error | `docker compose logs migrate`; most often a wrong `POSTGRES_PASSWORD` after the first start (the password is set once, when the volume is created) |
