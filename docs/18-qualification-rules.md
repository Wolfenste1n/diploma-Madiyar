# 18. Lead qualification rules (HOT, WARM, COLD)

Status: **where the two representatives of TOO «RUKUS» differ, the bot of the client follows the second one** (questionnaire of 16 December 2026). The author decided this on 25 December; a written confirmation of the client is still open. The profile in this repository and the labels of the evaluation sets keep the rules of the first answer (14 December), because all published results were measured with them. Both sets of rules are described here: 18.2 to 18.4 the first one, section 18.6 the one that is in use for the client. Cases 8, 10 and 11 of 18.3 were not asked and keep the proposal. In this document "the manager" is the first representative, who works in sales, unless the second one is named. The rules are in YAML files, sections `classification` and `handoff`: the profile `agent/profiles/technical_insulation/qualification.yaml` and the configuration of the client made from it. The agent applies the rules in code, from top to bottom; the language model only extracts the fields.

Pilot client: TOO «RUKUS», Karaganda. The company supplies technical thermal insulation Rokaflex (synthetic rubber, made by Rokacell), Technonikol membranes, films and waterproofing, and extruded polystyrene (XPS). Customers are mostly installation and construction companies, designers and industrial sites. Inquiries come through WhatsApp, phone, e-mail and the site form, which opens a WhatsApp chat. A typical inquiry ends with a commercial offer (КП) that the manager prepares within a working day. The pilot client changed from Altay Santeh Opt to RUKUS in December 2026 (see 11.1, DIP-12).

## 18.1 What the manager needs from a lead

| Field | Example | Why it matters |
|---|---|---|
| Product category | pipe insulation, rolls, self-adhesive rolls, accessories, membranes, waterproofing, XPS | Who prepares the offer, which catalog |
| Size | pipe 22 mm, insulation 13 mm; roll 19 mm; membrane type | Price and stock depend on it |
| Volume | 300 running metres, 120 m², 40 rolls, or a specification file | Price, delivery, packing (pipes come in 2 m lengths and full boxes) |
| City | Karaganda, Temirtau, Astana | Delivery terms |
| Deadline | today, this week, for a project in spring | Priority and planning |
| Phone, name, company | +7 7xx …, Ерлан, TOO «…» | Call back, offer for a legal entity with VAT |

Required for a complete card: category, size, volume, city, deadline, phone. Name and company are asked last. With `ask_name: true` (the pilot configuration) the agent does not trust the name of the messenger profile and asks the customer; without an answer to the second question it goes on.

## 18.2 Classes

| Class | Meaning for the manager | Rule (all conditions) | What happens |
|---|---|---|---|
| HOT | Ready to buy or needs an offer now; call within 15 minutes in working hours | intent = buy, price or consultation; needed today or this week; phone given. Also every inquiry with a specification or project file | The lead goes to Bitrix24 at once; the manager gets a notification in Telegram |
| WARM | Real interest, not urgent or not complete | intent = buy, price, availability or consultation; product category known; not HOT | The lead goes to Bitrix24; the manager calls during working hours |
| COLD | No purchase intent or no product | everything else (general questions, suppliers offering goods, job seekers, unclear messages) | The lead is stored in Bitrix24 for the record; no notification |

Handoff (the agent stops answering and the manager continues the chat) is separate from the class: a HOT, WARM or COLD lead can be handed off.

The time for the call in the table (15 minutes) is that of the first representative; the second one named up to 30 minutes.

## 18.3 Borderline cases

The decisions in the last column come from the questionnaire of the first representative of 14.12.2026 (Google Form). Seven of the eleven cases were asked directly (1–4, 6, 7, 9), case 5 through the question about the amount; cases 8, 10 and 11 keep the proposal. Changes against the proposal are in bold.

The supervisor's example "the customer needs it today but does not know the size and the connection type" becomes, for this client, case 1.

| # | Situation | Proposed class | When the manager takes over | Implemented as | Manager's decision |
|---|---|---|---|---|---|
| 1 | Needs pipe insulation today, does not know the pipe diameter or the thickness ("монтажник уехал"); gave a phone | HOT | At once: the agent marks the size as "не знает, уточнит менеджер", does not ask further and hands the chat over; the manager calls and helps to choose | `unknown_patterns`, `urgent_unknown_handoff` (test `test_urgent_lead_with_unknown_size_goes_to_manager`) | HOT, at once (agreed) |
| 2 | Same as 1, but no phone yet | WARM until the phone is given, then HOT | Right after the phone | The agent asks for the phone next; the same rule fires when it arrives | WARM until the phone (agreed) |
| 3 | Sends a specification, a project page or a photo of a drawing | HOT | At once: the agent does not read files, the manager does | `attachment_handoff`, `attachment_class: HOT` (test `test_specification_file_goes_to_manager_as_hot`) | HOT, at once (agreed) |
| 4 | Knows the material and the size but not the volume ("считаем объект") | WARM | After the dialogue: the volume is marked for the manager, the agent goes on with the city and the deadline | `unknown_fields: [quantity]`; class rule "details known, volume unknown, phone" → HOT | **HOT** if a phone is left: the manager calls and helps to count the volume |
| 5 | Large project planned for spring, asks for a preliminary price | WARM (HOT above [volume or amount threshold]) | After the phone | Class rule `budget: min 100000` | WARM; **HOT from 100 000 ₸** regardless of the date |
| 6 | Asks only "сколько стоит метр трубки 22×13", no date, no phone | WARM | After the dialogue ends | The agent does not name prices that are not in the price list; "the manager will give the exact amount in the offer" | WARM (agreed) |
| 7 | Tender, contract, invoice or deferred payment | HOT if needed this week, else WARM | At once: these terms are not given by the agent | `out_of_scope_patterns` (тендер, договор, счёт на оплату, отсрочка); `class_cap: {out_of_scope: WARM}` | **WARM** in all cases; handed over at once |
| 8 | Technical question: which thickness for a cold line at −20 °C, outdoor or indoor | WARM | At once if the customer insists; the agent gives only general information from the catalog and does not calculate the thickness | Knowledge base and reply checks; the model's `needs_human` flag | Not asked; proposal kept |
| 9 | Small retail order (2 m of tube for an air conditioner) | WARM | After the dialogue; the manager decides whether to serve small orders | — | WARM (agreed) |
| 10 | Complaint about a previous delivery | not classified as a sale | At once (handoff reason "complaint") | `complaint_patterns` | Not asked; handed over at once |
| 11 | Supplier offers his goods, job seeker, spam | COLD | Never | — | Not asked; proposal kept |

## 18.4 Handoff rules

| Trigger | Detected by | Agent behaviour after handoff |
|---|---|---|
| Customer asks for a person ("позовите менеджера", "перезвоните") | Patterns in the profile | Sends one message that a manager will answer, then stays silent in this chat; two exceptions: thanks for a missing phone number, and one answer to "when will you answer?" |
| File or photo (specification, project) | Message type | Same; the lead is HOT |
| Urgent lead with a phone where the customer does not know a size or the volume | Code, after the fields are merged | Same; the lead is HOT |
| Complaint | Patterns in the profile and the model's flag | Same |
| Tender, contract, invoice, deferred payment, discount request | Patterns in the profile | Same |
| Question the knowledge base cannot answer (price not in the list, stock, delivery cost) | Reply checks and the model's flag | Says that the manager will clarify in the offer; hands off if the customer insists |
| Model unavailable or invalid output | Code | Same |
| Manager writes to the customer himself (WhatsApp Business app, iteration 2) | Message echo from WhatsApp | Silent from that moment |

The agent returns to the chat when the manager gives it back (`/release`), closes the chat (`/close`), or has not answered for the time in `session.release_handoff_after_hours` (4 hours in the profile); after `/close` the customer's next message starts a new conversation.

### Advice, misspelt words and products outside the price list (21.12.2026)

- A customer who asks for advice first and then names the product, the deadline and the phone is a buyer: `consultation` counts like `buy` in the class rules. A question in the middle of a purchase does not change its intent.
- "На следующей неделе" is a planned purchase, not "this week", so it does not make a lead HOT.
- Misspelt or cut-short product words ("пенаплекс", "мембр") are corrected in code (`typo_words` and the names in the price list) before the rules and the search are applied. A word with two possible meanings is left as it is.
- For a product outside the price list the agent may first say a fact from the manufacturer's catalog (`price_list.off_list_info`), then hands the request over. Prices and stock of such products come only from the manager.
- The agent does not calculate the amount of material; the manager does.

### Notifications, promises and the card (23–24.12.2026)

- The manager is notified at once about every request, not only HOT ones (`notifications.first_note`, `defer_outside_hours: false` in the client configuration; the general profile keeps the earlier rule of 14.12). The classes stay.
- The agent does not promise stock, a delivery date or that an order will be accepted, also for products that can be supplied to order.
- The card in Bitrix24 is updated after every message until the manager answers the customer or changes the card.
- A question the customer passes over is asked at most twice (up to five times if he asks something himself or promises to answer); then the field is marked "уточнит менеджер" and the dialogue goes on.
- "Да, но нужно 200 м2" is a correction, not a confirmation: the card is shown again.
- After a confirmed request a correction or a cancellation goes to the manager, a request for a person or a complaint hands the chat over, a new product starts a new request.

### Questions, terms and the course of the dialogue (25.12.2026)

These rules are switched on in the client configuration (`handoff.model_needs_human: soft`); the general profile keeps the earlier behaviour.

- **Contract, invoice, deferred payment:** the manager gets a note at once and, for the client, the class is HOT as for every inquiry about a product (18.6); in the profile it is not higher than WARM, as in the answer of 14.12. New: the agent does not stop, it says that the manager prepares the documents and collects the rest of the request. *To be confirmed by the client.*
- **A question the agent cannot answer** (a guarantee, a payment method, a property of a product) goes to the manager as a note; the dialogue continues. A complaint, a request for a person or a file still hands the chat over.
- **A product outside the price list:** the agent says that there is no fixed price, takes the request, the manager decides.
- **Size and unit are asked:** "Пеноплекс" without a thickness or "200" without a unit is not a complete request. "Не знаю" is a valid answer: the manager chooses.
- **A cancelled request** ("отмените, уже купил") is closed with the class COLD and the manager is told.
- **"Да, 12 пачек"** with the values of the card is a confirmation; with another value it is a correction.
- **Kazakh:** a question without a prepared Kazakh answer is passed to the manager; the model does not answer it freely.
- The earlier rule stays: the agent does not calculate the amount of material. The calculation from the price list exists in the code and is switched off (`price_list.per_unit`).

## 18.5 Questions for the manager

1. Do the three classes and their meaning match how inquiries are handled now?
2. Decisions for cases 1–11 in 18.3.
3. Threshold for a large order that is HOT regardless of the date (metres, m² or tenge).
4. Are small retail orders served, and from which volume?
5. Working hours for instant notifications and who receives them.
6. Which Bitrix24 mode and stages are used (leads or deals only), and which stage the manager moves a lead to after the call (see DIP-25).

### Answers of the first representative (14.12.2026)

1. The three classes and their meaning: agreed.
2. Cases 1–11: see the last column of 18.3.
3. Large order threshold: from 100 000 ₸ the lead is HOT regardless of the date.
4. Small retail orders are WARM; whether they are served at all was not asked.
5. Notifications go to the sales manager. HOT leads at once, also at night and on weekends; the others in the morning of the next working day. The manager calls back on a HOT lead within 15 minutes in working hours (Mon–Fri 9:00–18:00).
6. Bitrix24 works with deals only (no leads); inquiries are rarely recorded in Bitrix24 now.
7. Prices: the agent may give exact prices from the price list once the list is provided; until then it names no prices.
8. Delivery: in Karaganda, to other cities of Kazakhstan, by a transport company.
9. The manager sends the catalog to the customer and rounds the volume to whole packages.

### Answers of the second representative (16.12.2026)

He is responsible for the whole cycle from purchasing to sales. The questions were the same. His main point: every inquiry is hot, because a quick answer decides who gets the order.

| Question | First representative (14.12), used in the profile and in the evaluation | Second representative (16.12), used for the client | Same? |
|---|---|---|---|
| Three classes and their meaning | Agreed | No decision; he asked how the sorting would look | Open |
| Case 1, urgent, size unknown, phone given | HOT | HOT | Yes |
| Case 2, the same without a phone | WARM | HOT | **No** |
| Case 3, specification or photo of a project | HOT | HOT | Yes |
| Case 4, volume not known yet | HOT | HOT | Yes |
| Case 6, only the price is asked | WARM | HOT | **No** |
| Case 7, contract, invoice, deferred payment | WARM | HOT | **No** |
| Case 9, small order of a private person | WARM | HOT | **No** |
| Amount from which a lead is always HOT | 100 000 ₸ | Any amount | **No** |
| Call back on a HOT lead | Up to 15 minutes | Up to 30 minutes | **No** |
| Notes at night and on weekends | HOT at once, the others in the morning | All at once | **No** |
| Prices | Exact prices from the price list | Rather approximate prices, the exact offer from the manager; fixed prices are possible for some positions | **No** |
| Delivery | Karaganda, other cities, transport company | The same | Yes |

What this means for the project:

- Since 25 December the second answer has priority for the client (18.6). It was a change of the YAML file and of one new setting, `hot_call_minutes`.
- The evaluation is not changed: its labels follow the first answer, and new labels for the second one do not exist. The results describe how well the agent applies given rules, not which rules are better.
- Prices stay as they are: the agent names the exact price of the price list and says that the manager gives the final sum in the offer. This is a decision of the author; the second representative would rather give approximate prices.
- To be asked once more: a written confirmation of these rules.

## 18.6 Rules in use for the client since 25 December 2026

| Class | Rule | Call |
|---|---|---|
| HOT | Every inquiry about a product: wants to buy, asks for a price, for availability or for advice. A phone, an amount or a deadline is not needed; a contract, an invoice, a small order and a product outside the price list are HOT too. Also a file with a specification | Within 30 minutes in working hours |
| WARM | Wants something, but the product is not named yet | Within two hours |
| COLD | No interest in a purchase: a supplier, a job seeker, an unclear message; also a cancelled request | — |

The managers get a note about every request at once, also at night and on weekends.

**Consequence.** Almost every request is HOT, so the class no longer says whom to call first. The order of the calls follows from the deadline, the amount and the time of the message, which are in the card.
