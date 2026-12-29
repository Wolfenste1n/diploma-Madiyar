# A separate question about a person, 29 December 2026

Model `qwen3.5:4b`, home server, temperature 0.2. Texts of the questions: `agent/src/leadagent/core/person.py`. Sets: `agent/eval/questions/person_*.yaml` (docs/09, 9.12). `q.short` and `q.strict` hold the answer and the time in milliseconds, `rules` the word lists of the profile, `needs_human` the field of the usual answer (only where the usual answer was made).

| File | Content |
|---|---|
| `development.json`, `development_strict.json` | Development part: the short and the strict question |
| `held_out_seed42…44.json` | First held-out part, short question, three runs |
| `held_out_with_main_answer.json` | The same with the usual answer of the model before it |
| `held_out2_seed42…44.json` | Second held-out part, both questions about every message; the two-step way is "both yes" |
| `dialogues.json` | 174 development dialogues: messages with "yes" from both questions, before the filter for a name with a phone number |
| `first_reply.jsonl` | Time of the first reply with the question off and on |

Four more wordings were tried on the development part; they were slower or less exact and are not kept here.
