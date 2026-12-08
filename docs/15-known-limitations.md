# 15. Known limitations

| Area | Limitation | Effect | Plan or workaround |
|---|---|---|---|
| Model quality | A 7–9B model in 4-bit is weaker than large hosted models, especially in Kazakh | More clarifying questions, more handoffs | Retrieval, schema validation, handoff; the gap is measured in E2 |
| Hardware | In configuration H2 the LLM runs on a gaming PC that is not always on | Agent unavailable when the PC is off | Fallback 3–4B model on the home server; option H3 |
| Load | One worker and one GPU are sized for one small business | Queue grows at peak hours | More workers; a larger GPU; out of scope for the diploma |
| Languages | Russian is the main language; Kazakh and English are partly supported | Lower accuracy in Kazakh | Language detection in code; reported separately in the evaluation |
| Content types | Text only; photos are stretch goal FR-13; voice messages are not supported | Customer is asked to write text or is handed to a manager | Future work |
| Channels | Instagram and TikTok are out of scope | — | Future work |
| WhatsApp rules | Outside the 24-hour window only approved templates can be sent | Follow-ups are limited | Template for one reminder |
| Knowledge base | Answers only from the uploaded price list and FAQ; PDF tables are not parsed | Out-of-date price list gives out-of-date answers | Operator updates the price list; version shown in traces |
| Evaluation data | Few real dialogues are available; most test sets are synthetic | Results may not fully match real traffic | T1 reported separately; threats to validity in the evaluation chapter |
| Anonymization | Rule-based with manual check | A missed name in T1 is possible | T1 never leaves own servers |
| Messenger providers | Telegram and Meta see message content | Not under the system's control | Stated in the privacy section |
