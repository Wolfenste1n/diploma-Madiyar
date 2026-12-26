# 17. Operator guide

Sections 17.1 to 17.4 are for the business owner, the manager and the LeadUp operator; section 17.5 is for the customer who writes to the bot. No programming is needed.

## 17.1 Update the price list or FAQ

1. Prepare the file: `xlsx` or `csv` with the columns `name`, `category`, `price` (required) and `unit`, `in_stock`, `sku`, `brand`, `description` (optional); FAQ as a `md` file where every question starts with `## `.
2. Put the file into the `kb/` folder of the client on the server (or send it to the admin).
3. Run the update: `bash deploy/client.sh <client> run --rm api leadagent ingest /app/kb` (see [docs/12](12-deployment.md)) or `POST /kb/reload` with the admin token.
4. Read the report: number of products, errors with line numbers (missing columns, prices of 0 or less, duplicates) and the smoke test result. If there are errors, the old price list stays active.

A client in the strict price list mode has its prices in the configuration (`price_list` in `qualification.yaml`), because there the prices are written by code.

## 17.2 Change the qualification rules

Rules are in `qualification.yaml` of the client: required fields, what makes a lead HOT, WARM or COLD, and the handoff triggers. After a change, restart the containers `api`, `worker` and `telegram`. Keep a copy of the previous file.

## 17.3 For the manager

**What arrives.** The lead or deal appears in Bitrix24 with the first useful message and is updated after every message: fields, class, conversation. A note in Telegram comes when the customer asks for a person, complains, sends a file, asks something the agent must not decide, or confirms the request. If Bitrix24 is down, the note comes anyway and says that the card is not written yet. A file from Telegram is forwarded with the note.

**How the deal looks in Bitrix24.** The title says what to do first: "ГОРЯЧАЯ: Пеноплекс 50 мм, 20 листов, Караганда". The card has three blocks: *Заявка* (class, what is needed, volume, city, deadline, what the customer asks for (also his wishes, for example "звоните после шести"), what is missing), *Клиент* and *Сделка*. The comment holds only the conversation. When the request is confirmed or handed over, the deal gets a task "Позвонить клиенту" with a time: 15 minutes after a HOT request, two hours after the others. If this time is outside the working hours (before the opening, after the closing, a day off), the task is set to 15 minutes after the next opening, for every class.

| Stage | Who moves the deal there | Meaning |
|---|---|---|
| Бот собирает заявку | the agent | The customer is still answering; nothing to do |
| Заявка готова: позвонить | the agent | The customer confirmed the request or asked for a person |
| КП отправлено, Счёт и отгрузка, Ждём оплату | the manager | Work with the offer and the order |
| Продано, Отказ | the manager | End. If the customer cancels the request himself, the class becomes COLD and the field "Просит" says so; the manager closes the deal |

The fields, the stages and the layout are created by one command on a new portal: `bash deploy/client.sh <client> run --rm api leadagent bitrix-setup` (it can be run again, nothing is doubled).

**Buttons for the customer.** Under a question the customer sees ready answers ("50 мм", "На этой неделе", "Да, всё верно", "Исправить", "Позвать менеджера"). They are kept in `buttons` of the client file (without this setting there are no buttons); an answer in his own words works as before.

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

**Who writes to the customer.** After a handoff the agent stays silent until `/release` or until the time set in the client configuration passes without an answer. Two exceptions: it thanks the customer for a phone number that was missing, and it answers "when will you answer?" once.

**Who writes to the card.** As soon as the manager answers the customer, or changes the card in Bitrix24, the agent does not write to this card any more. So the manager can correct anything without fear that the agent will change it back.

**What the agent does not promise.** Stock, delivery dates, discounts and orders are always left to the manager; the agent only names prices from the price list.

## 17.4 Check that the agent works

- `GET /health` shows all parts as "ok".
- The command `/chats` in the bot shows the last conversations.
- `GET /metrics` (admin token) shows the number of dialogues, handoffs and invalid outputs for the day.

## 17.5 For the customer

This text can be given to customers as it is; the commands are the ones of the bot in Telegram.

**Who answers.** The first reply says that a virtual assistant is writing. It names prices only from the price list of the company and collects the request; stock, delivery time, discounts and the final sum are confirmed by the manager.

**How to write.** Write in Russian or in Kazakh, in your own words, in one message or in several short ones. Name the product and the size, the amount, the city and when you need it. Russian or Kazakh in Latin letters is understood too. Voice messages are not understood: please write text. A photo, a specification or another file is passed on to the manager.

**Buttons.** Under some questions there are ready answers, for example "50 мм", "На этой неделе", "Да, всё верно", "Исправить", "Позвать менеджера". You can press one or write your own answer. When the bot asks for the phone, a button sends the number of your Telegram account; you can also type another number.

**Before the request is accepted** the bot shows it and asks "Всё верно?". To change something, just write it: "нужно 250 листов", "в конце номера 76, а не 67". To cancel: "отмените, пожалуйста". Wishes such as "не звоните, пишите" or "звоните после шести" are written into the request for the manager.

| Command | What it does |
|---|---|
| `/manager` | Calls the manager. The same happens when you write "Позовите менеджера" |
| `/new` or `/start` | Starts a new conversation; the company keeps the earlier request |
| `/stop` | The bot stops answering in this chat. "Позовите менеджера" still reaches a person |
| `/continue` | The bot answers again |
| `/delete` | Deletes the conversation and your data from the bot |
| `/help` | Shows this list |

**After you have called the manager** the manager answers in the same chat, in working hours, and the bot is silent. It only thanks you for a phone number it did not have yet and tells you once when to expect an answer. If nobody answers for a time set by the company, the bot continues.

**Your data.** `/delete` removes your name, your phone, the conversation and the request from the database of the bot at once. It does not remove the deal that is already in the CRM of the company and the messages in the Telegram chat itself: for the CRM write "удалите мои данные", then the manager does it; the chat is deleted in Telegram. Without a request the texts are deleted after 90 days and the name, the phone and the company name one year after your last message (the company can set other times).
