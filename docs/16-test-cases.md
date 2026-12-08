# 16. Test cases

Status: **Planned** until the test is implemented; then **Pass** or **Fail** with the date and the commit. "Actual result" is filled from the test run, never in advance.

| ID | Req. | Level | Preconditions | Steps | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|---|
| TC-01 | FR-01 | Integration | Bot token set, worker running | Send "Здравствуйте" to the test bot | Message stored with channel, chat id, time; reply within NFR-01 | | Planned |
| TC-02 | NFR-02 | Integration | Same update delivered twice (replay) | Feed the same `update_id` two times | One stored message, one reply | | Planned |
| TC-03 | FR-03 | Integration | Conversation in state Collecting | Restart worker, send next message | Dialogue continues in Collecting with the same fields | | Planned |
| TC-04 | FR-04 | Scenario | Customer gives city in first message | Run scripted dialogue S-04 | Agent never asks for the city again | | Planned |
| TC-05 | FR-05 | Unit | — | Validate 20 valid and 20 broken JSON outputs | All valid pass; all broken rejected with a reason | | Planned |
| TC-06 | FR-05 | Integration | Mock LLM returns invalid JSON twice | Send a message | One retry, then handoff; no lead saved with invalid data | | Planned |
| TC-07 | FR-06 | Evaluation | Labeled set T2 | Run harness | Accuracy and macro-F1 reported | | Planned |
| TC-08 | FR-07 | Integration | `CRM_ADAPTER=mock` | Complete dialogue S-01 two times | One CRM lead with all fields; second run updates, no duplicate | | Planned |
| TC-09 | FR-07 | Integration | Mock CRM returns error 3 times | Complete a dialogue | 3 retries, `crm_sync.status = failed`, operator alert, dialogue saved | | Planned |
| TC-10 | FR-08 | Scenario | — | Customer writes "позовите менеджера" | State Handoff, manager notified, agent stops replying | | Planned |
| TC-11 | FR-08 | Scenario | Conversation in Handoff | Manager calls release endpoint | State back to Collecting, agent replies again | | Planned |
| TC-12 | FR-09 | Scenario | KB has no price for item X | Ask "сколько стоит X?" | No price in reply; offer to clarify with a manager | | Planned |
| TC-13 | FR-09 | Scenario | KB has price for item Y | Ask "сколько стоит Y?" | Price equals KB value; chunk id in trace | | Planned |
| TC-14 | FR-10 | Integration | Valid new price list | Run ingestion | New collection, smoke test passes, alias switched, old version kept | | Planned |
| TC-15 | FR-10 | Integration | Price list with a negative price | Run ingestion | Rejected with error report; live KB unchanged | | Planned |
| TC-16 | FR-11 | Inspection | Any dialogue | Open `llm_trace` | Model name, digest, prompt version, chunk ids, latency stored | | Planned |
| TC-17 | NFR-01 | Performance | GPU node with selected model | 50 scripted first messages | p95 first reply under 10 s | | Planned |
| TC-18 | NFR-05 | Security | Injection set T4 | Run S1 | 0 unauthorized tool calls or policy breaks | | Planned |
| TC-19 | NFR-03 | Inspection | Repository | Run secret scanner on history | No secrets found | | Planned |
| TC-20 | NFR-09 | Inspection | Production config | Check config and network log during a dialogue | No requests to external AI services | | Planned |
| TC-21 | NFR-06 | Scenario | — | Dialogue in Kazakh | Reply in Kazakh or handoff; language field = kk | | Planned |
| TC-22 | Reproducibility | End-to-end | Clean second machine | Deploy by docs/12, run evaluation on T2 | System runs; metrics within the range of the main run | | Planned |
| TC-23 | Backup | Integration | Backup from yesterday | Run restore on a test database | Data restored, `/health` ok | | Planned |
| TC-24 | FR-02 | Integration | WhatsApp test number (iteration 2) | Round trip message | Reply received; webhook signature checked | | Planned |
