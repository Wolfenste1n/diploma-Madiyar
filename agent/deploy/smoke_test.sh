#!/usr/bin/env bash
# Quick check after start: health, one test dialogue turn, metrics.
set -euo pipefail
cd "$(dirname "$0")/.."
PORT=$(grep -E '^API_PORT=' .env | cut -d= -f2-); PORT=${PORT:-8000}
TOKEN=$(grep -E '^ADMIN_TOKEN=' .env | cut -d= -f2-)
BASE="http://127.0.0.1:$PORT"

echo "== health"
curl -fsS "$BASE/health" | python3 -m json.tool

echo "== test message (real model, may take 5-20 s on the first call)"
curl -fsS -X POST "$BASE/chat" -H "X-Admin-Token: $TOKEN" -H 'Content-Type: application/json' \
  -d '{"chat_id":"smoke","text":"Здравствуйте, сколько стоит алюминиевый радиатор на 10 секций?"}' \
  | python3 -c 'import json,sys; r=json.load(sys.stdin); print("reply:", r["reply"]); print("state:", r["state"], "| lead:", r["lead"], "| flags:", r["flags"], "| model ms:", r["latency_ms"])'

echo "== metrics"
curl -fsS "$BASE/metrics" -H "X-Admin-Token: $TOKEN" | python3 -m json.tool | head -30
