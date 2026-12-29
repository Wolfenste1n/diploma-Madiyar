# Failures on real containers, 29 December 2026

`python3 scripts/failure_rehearsal.py demo` on the home server: separate stack, example profile, mock CRM, working model `qwen3.5:4b`. `before.json`: before the correction D-64, `after_run1.json` and `after_run2.json`: after it. Seconds are the length of the whole case, not the time to a reply. In a separate measurement before the correction the reply after an outage of the queue came after 366 s.

Not covered: Telegram and the internet connection, Bitrix24, a power cut of the whole computer (the containers were killed, the disk was not).
