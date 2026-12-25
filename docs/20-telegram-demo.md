# 20. Demonstration: one lead in Telegram from the first message to Bitrix24

Goal: show on one inquiry with missing parameters that the agent asks for them, builds the lead card and sends it to a test Bitrix24; that a repeated delivery of the same message creates no duplicate; and that after handoff the agent stops answering.

## 20.1 Setup

| Item | Value |
|---|---|
| Server | Home server, GTX 1650 Super 4 GB, Ubuntu; stack started with `bash deploy/client.sh <client> up -d` |
| Model | `qwen3.5:4b` (since 23 December 2026; the rehearsal in 20.3 used `qwen2.5:3b`), digest shown by `leadagent check` |
| Client configuration | TOO «RUKUS», made from the profile `technical_insulation`; knowledge base from the company site and the Rokaflex 2026 catalog (no prices yet) |
| Bitrix24 | Test portal in Classic CRM mode (with leads), inbound webhook with CRM and notification rights. In Simple mode Bitrix24 turns every lead into a deal at once (found on 12.12, DIP-25) |
| Telegram | Pilot bot; the customer writes from a second Telegram account; the manager's chat id is set in `MANAGER_TELEGRAM_CHAT_ID` |
| Screen | Telegram (customer), Telegram (manager), Bitrix24 lead list, terminal |

Before the demonstration: `leadagent check` shows `llm`, `knowledge_base`, `embeddings`, `queue` and `crm_health` as ok.

## 20.2 Script

| Step | Customer writes | Expected result | Evidence |
|---|---|---|---|
| 1 | "Здравствуйте, нужна изоляция на трубы" | First reply says that a virtual assistant of RUKUS answers; the agent asks for the pipe diameter and the insulation thickness | Telegram |
| 2 | "Труба 22 мм, толщина 13" | The agent asks for the volume; a lead appears in Bitrix24 with status "In progress" | Telegram, Bitrix24 |
| 3 | "300 метров" | The agent asks for the city | Telegram |
| 4 | "Темиртау, нужно на этой неделе" | The agent asks for the phone | Telegram |
| 5 | Phone number | Summary of the inquiry with a request to confirm | Telegram |
| 6 | "Да" | Lead card complete in Bitrix24: material, size, volume, city, deadline, phone, the class (HOT) and the chat in the comment; status "Processed"; the manager gets a notification | Bitrix24, manager chat |
| 7 | (terminal) `leadagent redeliver telegram <chat id>` | The last message passes through the intake again and is ignored: `ignored: true`, counts of messages and leads unchanged; no new reply in Telegram; still one lead in Bitrix24 | Terminal, Telegram, Bitrix24 |
| 8 | "Позовите менеджера" | The request is accepted already; the chat is handed over. One reply that a manager will answer; the manager gets a notification with the chat code | Telegram, manager chat |
| 9 | "Алло, есть кто?" | No automatic reply | Telegram |
| 10 | (manager) `/r <code> Здравствуйте, подготовлю КП до обеда` | The customer receives the manager's text from the bot | Telegram |

Optional steps for the borderline cases in section 18.3: a photo of a specification (immediate handoff, HOT) and "нужно сегодня, диаметр не знаю" (immediate handoff, HOT).

Step 7 reproduces what happens when Telegram sends the same update twice (for example, after a restart before the bot has confirmed it). The same protection is covered by the automatic test `test_redelivered_message_is_ignored`.

## 20.3 Rehearsal on 12 December 2026

A full dialogue was run on the home server through the Telegram bot with the test Bitrix24 portal (building materials configuration, before the switch to RUKUS).

| Check | Result |
|---|---|
| Missing parameters asked, card built, lead in Bitrix24 | Yes: one lead, updated by stage, confirmed by the customer |
| Repeated delivery (step 7) | `ignored: true`; messages 36 → 36, leads 2 → 2 |
| Silence after handoff | Covered by the automatic test `test_handoff_on_request_reads_the_message_first` (no reply to "Алло?", the manager is notified); to be shown live at the meeting |
| Problems found | Replies took 11–24 s because the model ran on the CPU after a reboot (fixed, 1.2 s per model call on the GPU); a corrected city and phone were not always taken; a correct total was blocked; the portal works in Simple CRM mode. Fixes: PR #4, DIP-23, DIP-25 |

## 20.4 Recording

The demonstration is recorded as a screen video; the Bitrix24 lead and the terminal output of step 7 are kept as screenshots and linked in DIP-12.
