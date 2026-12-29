# Demonstration of 12 steps without the client's data, 29 December 2026

`kazakh.json`: the short dialogue in Kazakh, three runs, read by hand.

`rehearsal.json`: three runs of `python3 scripts/demo_rehearsal.py demo --runs 3` on the home server, model `qwen3.5:4b`, a separate stack made by `deploy/new_client.sh demo technical_insulation`, mock CRM, invented customer and example prices. Every step has the text of the customer, the reply, the time in seconds and the list of failed checks (empty in all 36 steps).

The test chat was used, not Telegram, and the mock CRM, not Bitrix24: the buttons, the file with the price list, the stages of the deal and the task of the manager are not covered. The runs were made after the corrections D-62 and D-63 of docs/21, on the same dialogue on which the defects were found.
