#!/usr/bin/env bash
# Installation by docs/12, section 12.2, on a machine that has never seen the project (GitHub Actions), with a stand-in
# for the model server. Not for the server of a working bot: it builds leadagent:latest and removes its volumes at the end.
set -euo pipefail
cd "$(dirname "$0")/../.."
[ "${CI:-}" = true ] || { echo "only for a clean machine: set CI=true if you are sure"; exit 1; }
export COMPOSE_PROJECT_NAME=leadagent-clean
finish() { r=$?; [ $r = 0 ] || docker compose logs --tail 60; docker compose down -v >/dev/null 2>&1 || true; kill "${MODEL:-0}" 2>/dev/null || true; exit $r; }
trap finish EXIT
step() { echo; echo "== $1 (${SECONDS} s)"; }

step "settings and demo price list"
cp .env.example .env
sed -i "s/^ADMIN_TOKEN=.*/ADMIN_TOKEN=$(openssl rand -hex 24)/; s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 16)/" .env
cp data/kb_demo/* kb/
python3 tests/integration/stand_in_ollama.py 11434 & MODEL=$!

step "docker compose up"
docker compose up -d --build
step "knowledge base"
docker compose run --rm api leadagent ingest /app/kb --min-pass-rate 0.5
docker compose run --rm api leadagent check
for _ in $(seq 40); do curl -fsS http://127.0.0.1:8000/health 2>/dev/null | grep -q '"status":"ok"' && break; sleep 2; done
step "smoke test"
bash deploy/smoke_test.sh
echo "READY after ${SECONDS} s"

TOKEN=$(grep -E '^ADMIN_TOKEN=' .env | cut -d= -f2-)
say() { curl -fsS -X POST http://127.0.0.1:8000/chat -H "X-Admin-Token: $TOKEN" -H 'Content-Type: application/json' \
  -d "$(python3 -c 'import json,sys; print(json.dumps({"chat_id": "clean", "text": sys.argv[1], "name": "Test"}))' "$1")"; }
step "one dialogue to the accepted request"
STATE=""
for text in "Здравствуйте, нужен алюминиевый радиатор на 10 секций" "4 штуки" "Астана" "самовывоз" "завтра" "8 701 000 00 01" "да, всё верно" "да, всё верно" "да, всё верно"; do
  STATE=$(say "$text" | python3 -c 'import json,sys; r=json.load(sys.stdin); print(r["state"]); print(r["state"], "|", (r["reply"] or "")[:150].replace("\n", " "), file=sys.stderr)')
  [ "$STATE" = Done ] && break
done
[ "$STATE" = Done ] || { echo "the dialogue did not reach Done"; exit 1; }
docker compose exec -T api sh -c 'tail -n 1 /app/data/mock_crm.jsonl' | grep -q . || { echo "no record in the training CRM"; exit 1; }

step "copy of the database restored into an empty one"
BACKUP_DIR=$(mktemp -d); export BACKUP_DIR
bash deploy/backup.sh
count() { docker compose exec -T postgres psql -U leadagent -d "$1" -tAc "select (select count(*) from message), (select count(*) from lead), (select version_num from alembic_version)"; }
docker compose exec -T postgres createdb -U leadagent restored
docker compose exec -T postgres pg_restore -U leadagent -d restored < "$BACKUP_DIR"/leadagent_*.dump
[ "$(count leadagent)" = "$(count restored)" ] || { echo "the copy differs"; exit 1; }
echo "rows and schema version: $(count restored)"

step "after a restart the request is still there"
docker compose restart api worker
for _ in $(seq 40); do curl -fsS http://127.0.0.1:8000/health 2>/dev/null | grep -q '"status":"ok"' && break; sleep 2; done
curl -fsS http://127.0.0.1:8000/conversations -H "X-Admin-Token: $TOKEN" | python3 -c 'import json,sys; r=json.load(sys.stdin); assert any(c["state"] == "Done" for c in r), r; print("conversations:", len(r))'
echo "OK in ${SECONDS} s"
