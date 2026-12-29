# 28. Data sheet, ethics and accessibility

State on 25 December 2026.

## 28.1 Data sheet of the evaluation sets

| Question | Answer |
|---|---|
| What is in the sets | Dialogues between a customer and the agent, with the expected fields, the handoff and, since `insulation_test3`, the class |
| Where | `agent/eval/datasets/*.yaml` |
| Origin | All dialogues are synthetic. No message of a real customer is included |
| People in the data | Invented. Names are common first names, phone numbers are examples |
| Languages | Russian, Kazakh, mixed; about one third is Kazakh or mixed in the pilot sets |
| Labels | One set of labels by the rules of docs/18; for the sets of 25 December (`insulation_local_dev`, `insulation_test5`) a second blind labelling of 30 dialogues gave the same class in 28. `insulation_test3` was checked in a second blind pass (class and handoff 30 of 30, intent 28 of 30), `insulation_test4` in a second pass (45 of 45), both not independent of the first one. The client's manager has not labelled the sets, so agreement with a person is not known |
| Use | `*_dev` for tuning; a set whose errors were used for corrections is no longer held-out (docs/09) |
| Known bias | Dialogues are cleaner than real chats; most of them end with a complete request; prices and products of one client |
| Licence | The licence of the repository |
| Permission | See section 28.6: no real dialogue was collected, so no permission of customers was needed for these sets |
| Knowledge base in the repository | A demonstration price list and FAQ. Prices and documents of the pilot client are not published |

## 28.2 Personal data in operation

What is stored, where and for how long is described in docs/07 (section 7.9), docs/26 (section 26.7) and docs/13 (`RETENTION_DAYS`, `PERSONAL_DATA_DAYS`). In short: messages are deleted after 90 days, name, phone and lead fields one year after the last message, and a customer's data at once on request (`/delete`). The language model runs on the own server.

The disk of the server and the copies of the database are **not encrypted**. They are protected by the login to the server and by the closed ports. Whoever takes the disk can read them, so encryption is to be decided before the first real customer.

Before the first real customer the client must approve the consent text (docs/29) and Bitrix24 must confirm in writing where its data are stored.

## 28.3 Effects on people

| Group | Possible harm | What is done | What is left |
|---|---|---|---|
| Customers | Believe that they talk to a person | The first message and the answer to "are you a bot?" say that a virtual assistant answers | — |
| Customers | Get a wrong price or promise | Prices only from the price list by code; stock, dates and discounts only from the manager | A wrong statement about a product property is still possible |
| Customers who write in Kazakh, with errors or in slang | Worse service than for others | Prepared Kazakh answers, correction of typing errors, slang for sizes; a question without a prepared answer goes to a person | Lower accuracy in Kazakh; reported separately |
| Customers | Classified by the machine | The class orders the calls of the manager only. It describes one request, not the person, and is not kept as a rating | The manager should read WARM and COLD requests too |
| Sales manager | Work is controlled or replaced | The agent collects data and writes the card; the offer, the price for a volume and the sale stay with the manager, whose changes always win | Discuss with the client after the pilot |
| Environment | Electricity of a server that runs as long as the bot works | One small model on an existing computer | 0.65 Wh per dialogue for the graphics card (docs/27); the idle use of the whole computer is larger and was not measured |

## 28.4 Limits the project keeps

- No messages to people who did not write first; at most one reminder.
- No collection of data that is not needed for an offer.
- No use of real dialogues for the evaluation without written consent; no transfer of them to external models.
- No imitation of a named employee.

## 28.5 Accessibility

The customer uses his own messenger, so text size, contrast and screen reader support are those of Telegram or WhatsApp. The agent helps by:

- plain text without pictures; no menu that must be learned; one question at a time;
- answers to short, misspelt or dictated messages; long messages are accepted;
- a person on request at any moment.

Not supported: voice messages (the customer is asked to write), sign language, reading of photos.

The test chat page is a tool of the administrator and is not shown to customers. Checked on 27 December 2026 in Chrome 159 with prepared answers: axe-core 4.14.1 found no violations. Measurements found errors that the tool does not see, and they were corrected: overflow on a screen of 320 px, a new answer outside the screen at 200% zoom, no language mark on Kazakh messages, no visible labels for two fields. Contrast of text is 4.9:1 or higher, borders of the fields 3.6:1. At 400% zoom in a low window the message field is partly cut off. A test with a screen reader or with users was not made.

## 28.6 Permissions

State on 25 December 2026. "Written" means an answer in the questionnaire of the client.

| Material | Used for | Permission |
|---|---|---|
| Name of the company TOO «RUKUS» | Documents and the defence | Written, from both representatives (14 and 16 December) |
| Answers of the two representatives | docs/18, docs/19, without names and phone numbers | Given in the questionnaire for this project. A separate consent to quote them was not asked for |
| Price list and other documents of the client | Knowledge base of the bot on the own server | Given to the author for the bot. Not published: the repository has invented example prices |
| Real dialogues with customers | Nothing | **No permission.** One representative agreed on the condition that he sees the result first, the other one asked how it would look. The customers were not asked. No dialogue was collected |
| Names of the two experts of October (docs/02) | Evidence of relevance | [MADIYAR: is there a consent to publish the names? If not, replace them with the roles] |
| Scientific papers | Literature review | 13 PDF files are in the repository; papers/README.md names the licence of each and says for which of them no permission to distribute is known |
