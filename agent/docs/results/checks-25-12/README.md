# Raw results of the checks of 25 December 2026

The checks are described in [docs/21](../../../../docs/21-test-report-and-defect-log.md) and [docs/16](../../../../docs/16-test-cases.md).

| File | What it is |
|---|---|
| `gitleaks.txt` | Secret scan of all branches: 186 commits, nothing found |
| `pip-audit.json` | Dependency scan of the 44 packages in the image of the agent: no known vulnerabilities |
| `first_reply_and_load.jsonl` | First line: TC-17, 50 first messages with the pause for quick messages. The other lines: TC-30, 1, 3, 5 and 10 customers at the same time. Time in seconds |
| `gpu_memory.txt` | Used memory of the graphics card with the working model loaded and the desktop on (TC-29) |

Energy per dialogue (TC-41), as written by the measuring script: 38 dialogues in 1,200 s, 74.5 W on average for the graphics card, 0.65 Wh per dialogue.

Not kept as files: the report of `trivy` for the images of PostgreSQL, Redis and Qdrant, the output of `tcpdump` (TC-20) and the logs of the test runs. They are to be stored at the next run.
