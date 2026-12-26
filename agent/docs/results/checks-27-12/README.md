# Checks of 27 December 2026

| Check | Result |
|---|---|
| `gitleaks` over all branches, merge commits are not scanned | 213 commits, 12.06 MB, no leaks found |
| Clean installation on a new machine of GitHub Actions (`agent/tests/integration/clean_install.sh`), a stand-in for the model server | Ready after 52 s; one dialogue to the accepted request; a copy of the database restored with equal numbers of rows (16 messages, 2 leads, schema 0003); after a restart the request was still there |
| `pytest` on SQLite, code of DIP-65 | 1131 passed, 11 skipped (they need PostgreSQL, Redis or Qdrant); `ruff` and `mypy` without findings: `pytest-sqlite.txt` |
| The same tests on PostgreSQL 16 and Redis 7 | 1136 passed, 6 skipped (they need all three services and run separately, TC-44): `pytest-postgresql.txt` |
| `pytest-cov` | 89% of `src/leadagent`: `pytest-coverage.txt` |
| `bandit` | 0 High, 3 Medium, 16 Low in 9,094 lines: `bandit.txt` |
| `axe-core` 4.14.1 on the test chat page, seven states, prepared answers | No violations: `axe-test-chat.json`. What was measured by hand is in docs/28, section 28.5 |
