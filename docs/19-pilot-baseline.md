# 19. Pilot baseline: how leads are handled today

Purpose: record the current process at the pilot client, TOO «RUKUS» (Karaganda), before the agent is switched on, so that the prototype can be compared with it (baseline B3 in section 9.4).

The first-stage report describes two discussions with domain experts. This section adds what the experts could not give: how the pilot company's manager actually handles real inquiries today. At RUKUS most inquiries come to WhatsApp Business (directly or through the site form, which opens a WhatsApp chat), the rest by phone and e-mail; Bitrix24 is available, but by the answers in 19.5 almost no inquiry is recorded there.

Status: **protocol ready, data not yet collected.** Section 19.5 has only estimates of two representatives, and they differ. Nothing in this document is a measurement.

## 19.1 What is measured

| Indicator | Definition | Source |
|---|---|---|
| Volume of inquiries | New customer chats per week in WhatsApp Business; phone calls and e-mails counted separately if the manager logs them | Chat list for the period |
| Median time to first reply | Median of (time of the first manager reply − time of the customer's first message) over all new chats in the period; replies outside working hours are reported separately | Message timestamps |
| Share of inquiries without a CRM record | New chats in the period that have no lead or deal in Bitrix24, divided by all new chats | Chat list compared with Bitrix24 |
| Share of inquiries without any reply | Chats with no manager reply within 24 hours | Message timestamps |
| Time to commercial offer (additional) | Median time from the first message to the offer sent to the customer | Message timestamps, Bitrix24 |

## 19.2 Procedure

1. Period: two full working weeks before the agent is switched on (dates: [from]–[to]). Before that, the manager agrees to the procedure and the anonymization in writing.
2. The manager exports or screenshots the list of new chats for the period; the author fills the table in 19.3. Names and phone numbers are not copied: each chat gets a number.
3. Bitrix24 is checked for each chat by phone number (leads, deals and contacts, because the portal may work without leads, see DIP-25); only "has a record: yes or no" is stored.
4. The manager confirms the table; the date of confirmation is added below.
5. With the manager's written consent, up to 30 chats from the period are anonymized (names, phones, addresses and company names removed) and form the test set T1 (section 9.2).

## 19.3 Data table

| Chat no. | Channel | First customer message (date, time) | First manager reply (date, time) | Reply time, min | In Bitrix24 | Comment |
|---|---|---|---|---|---|---|
| 1 | | | | | | |

## 19.4 Results

| Indicator | Value | Period |
|---|---|---|
| Inquiries per week | | |
| Median time to first reply (working hours) | | |
| Median time to first reply (outside working hours) | | |
| Share without a CRM record | | |
| Share without any reply within 24 hours | | |
| Median time to commercial offer | | |

Confirmed by the manager: [name, date].

## 19.5 Estimates of the two representatives (questionnaires, 14 and 16 December 2026)

Before the chats are counted, two representatives of the client gave their own estimates. They are not measurements and are reported only as the starting point; the values in 19.4 replace them once the chats are counted.

| Indicator | First representative (14 December) | Second representative (16 December) |
|---|---|---|
| New inquiries in WhatsApp and Telegram per month | 6–10 | Almost none (0–2) |
| Where new customers come from | Visits to companies, referrals, tenders | Visits to companies, referrals; mostly customers from earlier work |
| Usual time to the first reply in working hours | Up to one hour | At once if possible; later if the question is not urgent |
| Time from the first message to the commercial offer | The same day | No figure: "the offer should not keep anyone waiting" (translated) |
| Inquiries recorded in Bitrix24 | Almost none; deals only, no leads | Bitrix24 is not used |
| Help with the count of chats | Yes; the history of the last 1–2 months may be used | Yes; the past can be written down from his words |
| Up to 30 anonymised chats for the test set | Yes, after he has seen the result | Asked how it will look: **this is not a consent** |

**The difference is important.** The estimates of the volume differ several times (6–10 against 0–2 per month). They may describe different phones or a different understanding of "new inquiry"; this was not checked. The documents of the project use 6–10 only where it is named as the estimate of the first representative.

**Consequences for the measurement.**

- With 0–10 inquiries a month two weeks give at most about five chats. A median of so few values says little. Therefore the chat history of the last 1–2 months of both representatives is counted, and the number of chats is reported next to every value.
- The count needs the messages themselves. Values "from memory" stay in this section and do not go into 19.4.
- A gain in working time cannot be shown with this volume. The comparison with the agent uses the share of inquiries with a complete record, the share without a reply and the time to the first reply, also outside working hours.
- Anonymised chats are used only after a written consent of both representatives and of the customers (docs/28, docs/29). No real chat has been collected.
