#!/usr/bin/env bash
# Create a new client stack on this server.
#   bash deploy/new_client.sh <name> <profile> [api_port]
#   e.g. bash deploy/new_client.sh demo building_materials 8010
# Profiles: folders in profiles/ (technical_insulation, building_materials, plumbing_heating, ...).
# The client's data lives in clients/<name>/ (not in git): .env, config/qualification.yaml, kb/.
set -euo pipefail
cd "$(dirname "$0")/.."

NAME=${1:?usage: new_client.sh <name> <profile> [api_port]}
PROFILE=${2:?usage: new_client.sh <name> <profile> [api_port]}
PORT=${3:-}
[[ "$NAME" =~ ^[a-z0-9][a-z0-9-]{1,30}$ ]] || { echo "name: lowercase letters, digits and '-' only"; exit 1; }
[ -d "profiles/$PROFILE" ] || { echo "no profile profiles/$PROFILE"; ls profiles; exit 1; }
DIR="clients/$NAME"
[ -e "$DIR" ] && { echo "$DIR already exists"; exit 1; }

if [ -z "$PORT" ]; then             # next free port from 8010
  PORT=8010
  while grep -qs "^API_PORT=$PORT$" clients/*/.env || ss -ltn 2>/dev/null | grep -q ":$PORT "; do PORT=$((PORT + 1)); done
fi

mkdir -p "$DIR/config" "$DIR/kb"
cp "profiles/$PROFILE/qualification.yaml" "$DIR/config/qualification.yaml"
if [ -f "profiles/$PROFILE/new_client.yaml" ]; then   # what the evaluated profile leaves out, see the header of that file
  cat "profiles/$PROFILE/new_client.yaml" >> "$DIR/config/qualification.yaml"
  # a question without an answer goes to the manager as a note and the dialogue goes on
  sed -i 's/^handoff:$/handoff:\n  model_needs_human: soft/' "$DIR/config/qualification.yaml"
fi
if [ -d "profiles/$PROFILE/kb" ]; then cp profiles/"$PROFILE"/kb/* "$DIR/kb/"; fi
cp .env.example "$DIR/.env"
sed -i "s/^ADMIN_TOKEN=.*/ADMIN_TOKEN=$(openssl rand -hex 24)/" "$DIR/.env"
sed -i "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 16)/" "$DIR/.env"
sed -i "s/^API_PORT=.*/API_PORT=$PORT/" "$DIR/.env"
cat >> "$DIR/.env" <<EOT

# ---------------------------------------------------------------- stack of this client
COMPOSE_PROJECT_NAME=la-$NAME
IMAGE_TAG=$NAME
CLIENT_DIR=./$DIR
EOT
chmod 600 "$DIR/.env"

echo "Client '$NAME' created in $DIR (profile $PROFILE, API port $PORT)."
echo "1) Edit $DIR/config/qualification.yaml (company block, messages) and put the price list into $DIR/kb/"
echo "2) Fill tokens in $DIR/.env (Telegram, WhatsApp, Bitrix24)"
echo "3) bash deploy/client.sh $NAME up -d --build"
echo "4) bash deploy/client.sh $NAME run --rm api leadagent ingest /app/kb"
