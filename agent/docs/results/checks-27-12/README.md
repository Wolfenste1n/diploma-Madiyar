# Checks of 27 December 2026

| Check | Result |
|---|---|
| `gitleaks` over all branches, merge commits are not scanned | 213 commits, 12.06 MB, no leaks found |
| Clean installation on a new machine of GitHub Actions (`agent/tests/integration/clean_install.sh`), a stand-in for the model server | Ready after 52 s; one dialogue to the accepted request; a copy of the database restored with equal numbers of rows (16 messages, 2 leads, schema 0003); after a restart the request was still there |
