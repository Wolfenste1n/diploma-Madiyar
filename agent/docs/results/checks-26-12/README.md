# Images of the databases, 26 December 2026 (DIP-55)

`trivy` 0.77.0, only High and Critical. "With a fix" means that a newer version of the package exists. The packages with a fix are listed in `images_with_fix.tsv`.

| Image | Digest | Findings | With a fix | State |
|---|---|---|---|---|
| `postgres:16.16-alpine` | sha256:e7642ac3e515 | 33 | 33 | used before and now (16-alpine was already this build) |
| `postgres:16.16-trixie` | sha256:8c56a5f8982c | 116 | 30 | tried, not taken |
| `redis:7-alpine (7.4.12)` | sha256:7f7d30b7fdd0 | 13 | 13 | used before |
| `redis:7.4.12-bookworm` | sha256:19f8c410eb39 | 12 | 0 | **used now** |
| `qdrant/qdrant:v1.20.3` | sha256:688a2aad51c5 | 89 | 37 | used before |
| `qdrant/qdrant:v1.20.4` | sha256:82ffd84c4e2f | 83 | 31 | tried, not taken |
| `qdrant/qdrant:v1.21.0` | sha256:2cbc4543e574 | 53 | 1 | **used now** |
| `image of the agent` | sha256:e610e025031a | 53 | 0 | built on 26 December |

**What is left.** PostgreSQL: 30 of the 33 findings are in `gosu`, a small program that the image runs once at the start to give up the rights of root; it reads nothing from the network. The other 3 are in `busybox`. No newer build exists. The Debian variant was not taken: it uses another C library, which sorts text differently, so the indexes of an existing database would have to be built again; its findings with a fix are the same 30. Qdrant: 1 finding in the files of its web page. None of the three databases has a port outside the internal network of the containers.

**Trial on a separate stack**, with copies of the working data:

| Check | Result |
|---|---|
| Copy of the database restored into `postgres:16.16-alpine` | Numbers of contacts, conversations, messages, leads and traces and the version of the schema are equal |
| Copy of the Redis data opened by `redis:7.4.12-bookworm` | Loaded without errors |
| Copy of the Qdrant data opened by v1.21.0 | 106 fragments; six questions in Russian and Kazakh return the same fragments with the same scores as the working version |
| Automatic tests with `qdrant-client` 1.21.0 | 924 passed, 4 skipped on SQLite; 928 passed on `postgres:16.16-alpine` and `redis:7.4.12-bookworm` |
