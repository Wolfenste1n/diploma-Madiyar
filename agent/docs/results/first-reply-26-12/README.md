# First reply and load, 26 December 2026 (DIP-52)

Working model `qwen3.5:4b` on GTX 1650 Super, PostgreSQL, knowledge base and settings of the pilot client, training CRM, pause for quick messages 2.5 s, free server. Time in seconds from the stored message (in a burst: from the last one) to the ready reply; delivery by Telegram is not included. All messages are invented.

| File | What it is |
|---|---|
| `first_reply.jsonl` | Four runs one after another on the same code: `wait` (the pause first, then the model, as before), `early` (the model works during the pause), `wait`, `early`. Each run: the 50 first messages of TC-17 and 10 bursts of two to four messages, 1.2 s apart |
| `load.jsonl` | TC-30 with `early`: 1, 3, 5 and 10 customers at the same time, 4 messages each |

| | Pause first, two runs | Model during the pause, two runs |
|---|---|---|
| First message, median | 7.5; 7.7 | 6.5; 6.5 |
| First message, p95 | 10.2; 10.1 | **8.6; 8.6** |
| First message, longest | 12.3; 12.4 | 11.3; 11.2 |
| Burst, median | 8.5; 8.7 | 7.0; 6.9 |
| Burst, longest of 10 | 10.0; 10.2 | 12.3; 9.9 |

In both pairs of runs nine of the ten bursts became faster and one slower ("Добрый день" / "цена на роклайт?": 7.5 and 7.5 s before, 12.3 and 9.4 s after); the reason was not found. Every burst got one answer.

| Customers at once | p95 on 25 December | p95 now |
|---|---|---|
| 1 | 14.5 | 12.0 |
| 3 | 27.0 | 24.3 |
| 5 | 39.2 | 38.4 |
| 10 | 77.1 | 78.8 |

One run each, so small differences mean nothing. With many customers the messages wait in the queue longer than the pause, and there is nothing to gain.
