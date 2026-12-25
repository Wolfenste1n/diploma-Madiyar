# 8. UX / prototype

This section has two parts. The mock-ups of October 2026 (8.2, 8.3) belong to the first pre-defense and to the first pilot candidate, a supplier of plumbing and heating goods. The pilot client was replaced in December 2026 (docs/01, docs/11). What was built is described from 8.4 on; it differs from the mock-ups in several points.

## 8.1 What was prototyped

People work in tools they already use: customers in a messenger, managers in the CRM. The prototype showed three key screens and the data contract between the agent and the CRM. All data on the mock-ups is invented (no real customers, no real prices); the metric tiles of the operator panel are empty.

## 8.2 Mock-ups of October 2026

![Figure 13. Mock-up: customer chat with the agent](../prototype/mockup_1_chat.png)

*Figure 13. Mock-up of October 2026: customer chat with the agent.*

![Figure 14. Mock-up: lead card in the CRM](../prototype/mockup_2_crm_lead_card.png)

*Figure 14. Mock-up of October 2026: lead card in the CRM as seen by the manager.*

![Figure 15. Mock-up: operator panel](../prototype/mockup_3_operator_panel.png)

*Figure 15. Mock-up of October 2026: operator panel with the handoff queue, metrics and qualification rules. This panel was not built.*

## 8.3 Scenario of the mock-ups

| Step | Actor | What happens on the mock-ups |
|---|---|---|
| 1 | Customer | Writes the keyword ПОДБОР in the messenger |
| 2 | Agent | Greets and offers the product groups (radiators, pipes, fittings, taps) |
| 3 | Customer | Answers in free text: radiators for a 2-room apartment |
| 4 | Agent | Asks for the connection type or a photo of the old radiator |
| 5 | Customer | Gives the deadline (next week) and delivery |
| 6 | Agent | Asks for name and phone, then hands over because a specialist is needed |
| 7 | System | Creates the lead card with class WARM, missing fields and a summary |
| 8 | Manager | Sees the notification and takes over the chat |

The scenario of the working system with the pilot client is in [docs/20](20-telegram-demo.md).

## 8.4 What was built instead

| Mock-up | Working system | Where in the code |
|---|---|---|
| Entry by a keyword, buttons with product groups | Any first message starts the dialogue. The first reply says that a virtual assistant answers. Buttons stand under a question with ready answers: size, unit, deadline, city, and "all correct / correct / call a manager" under the card; for the phone there is the button that shares the contact. The customer may always write his own text | `core/rules.py` (`choices`), `channels/telegram.py`; texts in `buttons` of the client profile |
| Photo of an old radiator is asked for | The agent does not ask for photos and does not read them. A file or a photo that the customer sends goes to the manager | `core/engine.py`, `core/notify.py` (`forward_file`) |
| Own page with a lead card, buttons "Take over chat" and "Change class" | The deal card of Bitrix24 with own fields: class, what is needed, volume, city, deadline, terms, what is missing, company, channel. The conversation is in the comment. When the request is ready or handed over, the deal moves to the stage "Заявка готова: позвонить" and gets a task with a deadline. The manager changes the card in Bitrix24 itself; after that the agent does not write to it | `crm/bitrix24.py`, `crm/bitrix24_setup.py` |
| Operator panel: handoff queue | Commands in the manager's Telegram chat: `/list` shows chats that wait, `/chat` a card with the last messages, `/r` answers the customer, `/release` returns the chat to the agent, `/stop`, `/continue`, `/close`, `/delete` | `core/manager_commands.py`, docs/17 |
| Operator panel: qualification rules, knowledge base | The file `qualification.yaml` of the client and the folder `kb/`; there is no editor | `core/rules.py`, `retrieval/ingest.py` |
| Operator panel: metrics | `GET /metrics` returns JSON: conversations by state, leads by class, reasons of handoffs, CRM status, latency, blocked replies. Quality metrics (F1, accuracy) come from the evaluation, not from the running system | `api.py`, `eval/` |
| Not on the mock-ups | Test chat page for the administrator: a message field, the reply, the lead card as data, state, flags and the time of the model | `static/demo.html` |

The buttons are shown in Telegram; in WhatsApp the same questions are sent as plain text. Pictures of the working screens are not in the repository.

## 8.5 Key scenario of the working system

| Step | Actor | What happens |
|---|---|---|
| 1 | Customer | Asks for a product or its price in free text |
| 2 | Agent | Says that it is a virtual assistant, answers with the line of the price list and asks for the first missing value |
| 3 | System | Creates a deal in the stage "Бот собирает заявку" as soon as the message is an inquiry, and updates it after every message |
| 4 | Customer | Answers one question at a time, with a button or in his own words |
| 5 | Agent | Shows the whole request and asks "Всё верно?" |
| 6 | Customer | Confirms, corrects or cancels |
| 7 | System | After "yes": the deal is ready, a task for the manager is created, the manager gets a note |
| 8 | Manager | Calls the customer or answers through the bot; the agent is silent as long as the manager is in charge |

A handoff can happen at any step; the reasons are in [docs/07, section 7.7](07-architecture-and-diagrams.md#77-state-diagram-dialogue-life-cycle).

## 8.6 Data contract (output of the model)

On the mock-ups the card had the fields `size`, `connection_type`, `handoff_required` and `handoff_reason`. They do not exist in the current schema: a size is a part of `product_details`, and the handoff is decided by code. The model returns this object (illustration):

```json
{
  "reply": "Подскажите, пожалуйста, какой объём нужен?",
  "lead": {
    "intent": "buy",
    "product_category": "xps",
    "product_details": "XPS 50 мм",
    "quantity": "",
    "project_type": "",
    "urgency": "this_week",
    "fulfilment": "delivery",
    "city": "",
    "budget": "",
    "name": "",
    "phone": "",
    "company": ""
  },
  "qualification": "WARM",
  "confidence": 0.8,
  "understood": true,
  "needs_human": false
}
```

Code checks every value against the words of the customer, computes the class and the missing fields and builds the card for the CRM. The fields and allowed values are in [docs/13, section 13.2](13-interfaces-and-api.md#132-lead-json-schema) and docs/06.

## 8.7 How users and external systems interact

Customers use the messenger they already have. Managers use Bitrix24 and the commands of the bot. The operator changes files on the server and uses the HTTP API with the admin token. External systems: Telegram by long polling, WhatsApp by a webhook, Bitrix24 through its REST API, the language model in Ollama on the own server. There is no external provider of a language model in the working system.

## 8.8 Limits of the user interface

- No test with real users has been made; the texts were checked on invented dialogues (docs/21).
- Every command about one chat needs the code of the chat (8 characters from the note).
- Rules are edited as a text file, so a mistake in the file is seen only at the restart.
- Accessibility of the chat and of the test page: docs/28, section 28.5.

## 8.9 Prototype files

Mock-up images: [prototype/](../prototype/README.md). The state of October 2026 is in the tag [`prob-period-1`](https://github.com/Wolfenste1n/diploma-Madiyar/tree/prob-period-1/prototype).
