# 19. Pilot baseline: how leads are handled today

Purpose: record the current process at the pilot client, TOO «RUKUS» (Karaganda), before the agent is switched on, so that the prototype can be compared with it (baseline B3 in section 9.4).

The first-stage report describes two discussions with domain experts. This section adds what the experts could not give: how the pilot company's manager actually handles real inquiries today. At RUKUS most inquiries come to WhatsApp Business (directly or through the site form, which opens a WhatsApp chat), the rest by phone and e-mail; leads are kept in Bitrix24.

Status: **protocol ready, data not yet collected.**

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

## 19.5 Manager's own estimate (questionnaire, 14.12.2026)

Before the chats are counted, the manager gave his own estimate. It is not a measurement and is reported only as the starting point; the values in 19.4 replace it once the chats are counted.

| Indicator | Manager's estimate |
|---|---|
| New inquiries in WhatsApp and Telegram | 6–10 per month |
| Where new customers come from | Visits to companies, referrals, tenders |
| Usual time to the first reply in working hours | Up to one hour |
| Time from the first message to the commercial offer | The same day |
| Inquiries recorded in Bitrix24 | Almost none; deals only, no leads |

Agreed procedure: the manager is ready to help with the count; because of the low volume the chat history of the last 1–2 months may be used instead of waiting two weeks. Up to 30 chats may be anonymized for the test set T1 after the manager has seen the result.
