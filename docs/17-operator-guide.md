# 17. Operator guide

For the business owner or the LeadUp operator. No programming is needed.

## 17.1 Update the price list or FAQ

1. Prepare the file: `xlsx` or `csv` with the columns `name`, `category`, `price` (required) and `unit`, `in_stock`, `sku`, `brand`, `description` (optional); FAQ as a `md` file where every question starts with `## `.
2. Put the file into the `kb/` folder of the client on the server (or send it to the admin).
3. Run the update: `leadagent ingest /app/kb` (see [docs/12](12-deployment.md)) or `POST /kb/reload` with the admin token.
4. Read the report: number of products, errors with line numbers (missing columns, prices of 0 or less, duplicates) and the smoke test result. If there are errors, the old price list stays active.

A client in the strict price list mode has its prices in the configuration (`price_list` in `qualification.yaml`), because there the prices are written by code.

## 17.2 Change the qualification rules

Rules are in `qualification.yaml` of the client: required fields, what makes a lead HOT, WARM or COLD, and the handoff triggers. After a change, restart the containers `api`, `worker` and `telegram`. Keep a copy of the previous file.

## 17.3 For the manager

**What arrives.** The lead or deal appears in Bitrix24 with the first useful message and is updated after every message: fields, class, conversation. A note in Telegram comes when the customer asks for a person, complains, sends a file, asks something the agent must not decide, or confirms the request. If Bitrix24 is down, the note comes anyway and says that the card is not written yet. A file from Telegram is forwarded with the note.

**How the deal looks in Bitrix24.** The title says what to do first: "ГОРЯЧАЯ: Пеноплекс 50 мм, 20 листов, Караганда". The card has three blocks: *Заявка* (class, what is needed, volume, city, deadline, what the customer asks for, what is missing), *Клиент* and *Сделка*. The comment holds only the conversation. When the request is confirmed or handed over, the deal gets a task "Позвонить клиенту" with a time: 15 minutes for a HOT request, two hours for the others, counted in working hours.

| Stage | Who moves the deal there | Meaning |
|---|---|---|
| Бот собирает заявку | the agent | The customer is still answering; nothing to do |
| Заявка готова: позвонить | the agent | The customer confirmed the request or asked for a person |
| КП отправлено, Счёт и отгрузка, Ждём оплату | the manager | Work with the offer and the order |
| Продано, Отказ | the manager | End. If the customer cancels the request himself, the class becomes COLD and the field "Просит" says so; the manager closes the deal |

The fields, the stages and the layout are created by one command on a new portal: `leadagent bitrix-setup` (it can be run again, nothing is doubled).

**Buttons for the customer.** Under a question the customer sees ready answers ("50 мм", "На этой неделе", "Да, всё верно", "Исправить", "Позвать менеджера"). They are kept in `buttons` of the client file; an answer in his own words works as before.

**Who may do it.** The manager's chat is set by the admin, or the manager sends `/login <code>` to the bot. `/managers` shows who receives requests, `/kick <last 4 digits>` removes a person.

| Command | What it does |
|---|---|
| `/chats` | last conversations |
| `/list` | chats that wait for the manager |
| `/chat <code>` | card and conversation |
| `/r <code> <text>` | answer the customer in the name of the company |
| `/release <code>` | give the chat back to the agent |
| `/stop <code>`, `/continue <code>` | switch the agent off and on in this chat |
| `/close <code>` | close the request |
| `/delete <code>` | delete the conversation and the contact data from the agent |

The code is the 8 characters from the note; all of them are needed.

**Who writes to the customer.** After a handoff the agent stays silent until `/release` or until the time set in the client configuration passes without an answer.

**Who writes to the card.** As soon as the manager answers the customer, or changes the card in Bitrix24, the agent does not write to this card any more. So the manager can correct anything without fear that the agent will change it back.

**What the agent does not promise.** Stock, delivery dates, discounts and orders are always left to the manager; the agent only names prices from the price list.

## 17.4 Check that the agent works

- `GET /health` shows all parts as "ok".
- The command `/chats` in the bot shows the last conversations.
- `GET /metrics` (admin token) shows the number of dialogues, handoffs and invalid outputs for the day.
