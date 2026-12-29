# 20. Demonstration: one lead in Telegram from the first message to Bitrix24

Goal: show on one inquiry with missing parameters that the agent asks for them, builds the lead card and sends it to a test Bitrix24; that a repeated delivery of the same message creates no duplicate; and that after handoff the agent stops answering.

## 20.1 Setup

| Item | Value |
|---|---|
| Server | Home server, GTX 1650 Super 4 GB, Ubuntu; stack started with `bash deploy/client.sh <client> up -d` |
| Model | `qwen3.5:4b` (since 23 December 2026; the rehearsal in 20.3 used `qwen2.5:3b`), digest shown by `leadagent check` |
| Client configuration | TOO «RUKUS», made from the profile `technical_insulation`, with the price list of March 2026 (strict mode) |
| Bitrix24 | Test portal in Simple CRM mode (deals), prepared with `leadagent bitrix-setup`; inbound webhook with the rights `crm` and `im` |
| Telegram | Pilot bot; the customer writes from a second Telegram account; the manager's chat id is set in `MANAGER_TELEGRAM_CHAT_ID` |
| Screen | Telegram (customer), Telegram (manager), Bitrix24 lead list, terminal |

The commands `leadagent …` run inside the container: `bash deploy/client.sh <client> run --rm api leadagent check`.

Before the demonstration: `leadagent check` shows `llm`, `knowledge_base`, `embeddings`, `queue` and `crm_health` as ok.

## 20.2 Script

| Step | Customer writes | Expected result | Evidence |
|---|---|---|---|
| 1 | "Здравствуйте, сколько стоит пеноплекс 50?" | The first reply says that a virtual assistant answers and sends the price list; then the line of the price list (₸ per m³) and the question about the volume. A deal appears in Bitrix24 in the stage "Бот собирает заявку" | Telegram, Bitrix24 |
| 2 | "200" | "200 — это листы, упаковки, рулоны, м² или м³?" | Telegram |
| 3 | "листов, а гарантия есть?" | The unit is stored; the question goes to the manager as a note, the dialogue goes on | Telegram, manager chat |
| 4 | "Темиртау" | The agent asks for the deadline | Telegram |
| 5 | "на следующей неделе" | The agent asks for the phone | Telegram |
| 6 | Phone number, then the name | Summary of the request and "Всё верно?" | Telegram |
| 7 | "Да, но нужно 250 листов" | The summary again with 250: a correction is not a confirmation | Telegram |
| 8 | "Да" | "Заявка принята". The deal moves to "Заявка готова: позвонить", its fields are filled, the title says "Пеноплекс 50 мм, 250 листов, Темиртау", there is a task "Позвонить клиенту"; the manager gets a notification | Bitrix24, manager chat |
| 9 | (terminal) `leadagent redeliver telegram <chat id>` | The last message passes through the intake again and is ignored: `ignored: true`; no new reply, still one deal | Terminal, Telegram, Bitrix24 |
| 10 | "Позовите менеджера" | The chat is handed over: one reply, a note with the chat code for the manager | Telegram, manager chat |
| 11 | "Алло, есть кто?" | No automatic reply | Telegram |
| 12 | (manager) `/r <code> Здравствуйте, подготовлю КП до обеда` | The customer receives the manager's text from the bot | Telegram |

The same dialogue in Kazakh (short): "Сәлеметсіз бе, пеноплекс 50 мм керек" → "30 қаптама" → "Қарағанды" → "келесі аптада" → phone → name → "иә, дұрыс".

Optional steps: a photo of a specification (immediate handoff, HOT); "ой, отмените, уже купили" before the confirmation (the request is closed, the manager is told); "нужно ОСП 12 мм" (not in the price list: the request is taken, the manager decides).

Step 9 reproduces what happens when Telegram sends the same update twice (for example, after a restart before the bot has confirmed it). The same protection is covered by the automatic test `test_redelivered_message_is_ignored`.

### The same demonstration without the client's data

The configuration, the price list and the portal of the client are not in the repository. Anybody can repeat the scenario with the example profile and invented prices, from the folder `agent`:

```bash
bash deploy/new_client.sh demo technical_insulation      # settings in clients/demo, CRM_ADAPTER=mock by default
bash deploy/client.sh demo up -d --build
bash deploy/client.sh demo run --rm api leadagent ingest /app/kb
```

- **Without tokens.** Open the test chat at `http://127.0.0.1:<API_PORT from clients/demo/.env>` and enter `ADMIN_TOKEN` from the same file. The cards are written to `/app/data/mock_crm.jsonl` in the container instead of Bitrix24.
- **Step 9** for the test chat: `bash deploy/client.sh demo run --rm api leadagent redeliver test <chat id>`.
- **Step 12** without Telegram: `POST /handoff/<conversation id>/reply` with the admin token (docs/13); the conversation id is shown by `GET /conversations?state=Handoff`.
- **With Telegram:** put the token of an own test bot into `clients/demo/.env` and start `bash deploy/client.sh demo --profile telegram up -d`.
- **What is different:** the prices are examples, the company is called ТеплоДемо, there are no buttons until `buttons` is filled in, no price list file is sent, and there is no deal with stages and a task, because these belong to Bitrix24. The words of the replies can differ, because the model writes a part of them.

- **What `new_client.sh` adds to the profile:** the question about the unit, the question about the name and the note to the manager about a question without an answer. The profile itself does not have them, because the evaluation runs on it.

All 12 steps can be checked with one command, for example before the demonstration; it refuses a stack with a real CRM:

```bash
python3 scripts/demo_rehearsal.py demo --runs 3
```

**Result of 29 December 2026** (home server, `qwen3.5:4b`, separate stack next to the working bot): 36 of 36 steps as expected in three runs in a row, one lead in each run, one unchanged lead after the repeated delivery, no reply after the handoff. The first reply came within 9.6 s at most, later replies that need the model within 6.6 s, the others at once. The short dialogue in Kazakh was completed three times out of three; the name of the category in its summary is still Russian. Before the corrections steps 2 and 3 failed (D-62, D-63 in docs/21). Files: `agent/docs/results/demo-29-12/`. Not covered: Telegram itself and Bitrix24.

## 20.3 Rehearsal on 12 December 2026

A full dialogue was run on the home server through the Telegram bot with the test Bitrix24 portal (building materials configuration, before the switch to RUKUS).

| Check | Result |
|---|---|
| Missing parameters asked, card built, lead in Bitrix24 | Yes: one lead, updated by stage, confirmed by the customer |
| Repeated delivery (now step 9) | `ignored: true`; messages 36 → 36, leads 2 → 2 |
| Silence after handoff | Covered by the automatic test `test_handoff_on_request_reads_the_message_first` (no reply to "Алло?", the manager is notified); to be shown live at the meeting |
| Problems found | Replies took 11–24 s because the model ran on the CPU after a reboot (fixed, 1.2 s per model call on the GPU); a corrected city and phone were not always taken; a correct total was blocked; the portal works in Simple CRM mode. Fixes: PR #4, DIP-23, DIP-25 |

## 20.4 Recording

No recording exists yet. It will be made at the live demonstration: a screen video, screenshots of the Bitrix24 deal and of the terminal output of step 9, linked in DIP-12. Only invented customers and a test portal are shown.
