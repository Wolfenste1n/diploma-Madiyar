# 17. Operator guide

For the business owner or the LeadUp operator. No programming is needed.

## 17.1 Update the price list or FAQ

1. Prepare the file: `xlsx` or `csv` with columns `name`, `category`, `price`, `unit`, `in_stock`; FAQ as a `md` file with one question and answer per section.
2. Put the file into the `data/kb/` folder on the server (or send it to the admin).
3. Run the update: `POST /kb/reload` with the admin token, or ask the admin.
4. Read the report: number of products, errors (missing columns, prices of 0 or less, duplicates) and the smoke test result. If there are errors, the old price list stays active.

## 17.2 Change the qualification rules

Rules are in `config/qualification.yaml`: required fields, what makes a lead HOT, WARM or COLD, and the handoff triggers. After a change, restart the worker. Every change is a commit with a short description.

## 17.3 For the manager

- A new lead appears in Bitrix24 with the class, a short summary, missing fields and a link to the chat.
- A handoff arrives as a Bitrix24 notification with the reason. The agent stops answering in this chat.
- To return the chat to the agent, press "Release" (or call the release endpoint).
- If the class is wrong, change it in Bitrix24; corrections are collected as labels for the evaluation.

## 17.4 Check that the agent works

- `GET /health` shows all parts as "ok".
- The metrics page shows the number of dialogues, handoffs and invalid outputs for the day.
