# 15. Known limitations

| Area | Limitation | Effect | Plan or workaround |
|---|---|---|---|
| Model quality | A 4B model in 4-bit is weaker than large hosted models, especially in Kazakh | More clarifying questions, more handoffs | Rules in code, retrieval, schema validation, handoff; the comparison with a hosted model (E2) has not been run yet |
| Hardware | One home server; without power or internet the agent does not answer | Telegram keeps undelivered messages for up to 24 hours: after a short break they are answered, after a longer one they are lost | A second server is out of scope |
| Load | One worker and one GPU are sized for one small business | Queue grows at peak hours | More workers; a larger GPU; out of scope for the diploma |
| Languages | Russian is the main language; Kazakh and English are partly supported | Lower accuracy in Kazakh | Language detection in code; reported separately in the evaluation |
| Content types | Files and photos are not read; voice messages are not supported | A file or photo from Telegram is forwarded to the manager; on a voice message the customer is asked to write text. Files from WhatsApp are not forwarded, the customer is told so | Future work |
| Channels | Instagram and TikTok are out of scope | — | Future work |
| WhatsApp rules | Outside the 24-hour window only approved templates can be sent | Follow-ups are limited | Template for one reminder |
| Knowledge base | Answers only from the uploaded price list and FAQ; PDF tables are not parsed | Out-of-date price list gives out-of-date answers | Operator updates the price list; version shown in traces |
| Evaluation data | All dialogues are synthetic and have one set of labels, without a second annotator; there is no consent for real ones yet | Results may not match real traffic | T1 reported separately when it exists; threats to validity in the evaluation chapter |
| Held-out set | 45 synthetic dialogues, 34 of them scored for the complete card, 6 handoffs | More complete cards than each baseline is shown (p < 0.001); the advantage in the class and the handoff rate are not certain | Real dialogues; labels of the client's manager |
| Invented facts | The automatic check knows prices, percentages, phone numbers and listed promises; an invented property of a product is not noticed (3 of 41 probes on 25 December: delivery, number of pieces, guarantee) | A wrong statement may reach the customer | Prices only from code, short replies, the manager confirms the request |
| Two messages in a row | Short messages sent within a few seconds are answered together (`JOIN_MESSAGES_S`). A message that comes while the model already works on the previous one is answered separately | Sometimes two replies instead of one | A longer pause; it makes every answer slower |
| Bitrix24 contact name | A name the customer gives after the contact was created stays in the card and the comment, the contact is not renamed | The manager may see the Telegram name in the contact | Future work |
| Checked only with fake servers | WhatsApp; the behaviour after a restart, an outage of Bitrix24 and a taken-over card are covered by automatic tests, not by a long run on the real services | Surprises are possible in the pilot | Pilot with a test portal first |
| Anonymization | Rule-based with manual check | A missed name in T1 is possible; the export itself is not written yet | T1 never leaves own servers |
| Messenger providers | Telegram and Meta see message content | Not under the system's control | Stated in the privacy section |
