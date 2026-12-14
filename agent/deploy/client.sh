#!/usr/bin/env bash
# Run docker compose for one client stack:  bash deploy/client.sh <name> <compose args...>
#   bash deploy/client.sh brother up -d --build
#   bash deploy/client.sh brother --profile telegram up -d
#   bash deploy/client.sh brother logs -f worker
#   bash deploy/client.sh brother run --rm api leadagent check
set -euo pipefail
cd "$(dirname "$0")/.."
NAME=${1:?usage: client.sh <name> <compose args...>}
shift
[ -f "clients/$NAME/.env" ] || { echo "no clients/$NAME/.env (create it with deploy/new_client.sh)"; exit 1; }
exec docker compose --env-file "clients/$NAME/.env" "$@"
