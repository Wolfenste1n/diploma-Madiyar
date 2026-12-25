#!/usr/bin/env bash
# First-time setup of the home server (Ubuntu 22.04 or newer, NVIDIA GTX 1650 Super).
# Run from the project folder:  bash deploy/server_setup.sh
# The script is safe to run again. It asks for sudo where needed.
set -euo pipefail
cd "$(dirname "$0")/.."

say() { printf '\n\033[1m== %s\033[0m\n' "$*"; }

say "1/6 NVIDIA driver"
if ! command -v nvidia-smi >/dev/null; then
  echo "nvidia-smi not found. Install the driver first:"
  echo "  sudo ubuntu-drivers install && sudo reboot"
  exit 1
fi
nvidia-smi --query-gpu=name,memory.total,memory.used,driver_version --format=csv

say "2/6 Docker"
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER"
  echo "Docker installed. Log out and back in (or run: newgrp docker), then run this script again."
  exit 0
fi
docker compose version

say "3/6 Ollama"
if ! command -v ollama >/dev/null; then
  curl -fsSL https://ollama.com/install.sh | sh
fi
sudo mkdir -p /etc/systemd/system/ollama.service.d
OVERRIDE=/etc/systemd/system/ollama.service.d/override.conf
if [ -f "$OVERRIDE" ] && ! cmp -s deploy/ollama-override.conf "$OVERRIDE"; then
  sudo cp "$OVERRIDE" "$OVERRIDE.bak-$(date +%Y%m%d%H%M%S)"  # your own settings are kept next to the new file
fi
sudo cp deploy/ollama-override.conf /etc/systemd/system/ollama.service.d/override.conf
sudo systemctl daemon-reload
sudo systemctl restart ollama
sleep 3
curl -fsS http://127.0.0.1:11434/api/version && echo

say "4/6 Firewall: Ollama only for this machine and Docker networks"
if command -v ufw >/dev/null; then
  sudo ufw allow OpenSSH >/dev/null
  sudo ufw allow from 172.16.0.0/12 to any port 11434 proto tcp >/dev/null
  sudo ufw deny 11434/tcp >/dev/null
  if sudo ufw status | grep -q "Status: active"; then
    sudo ufw status | grep -E "11434|OpenSSH" || true
  else
    echo "The rules are added, but the firewall is off. Turning it on closes every other incoming port of this machine."
    echo "Allow the ports of your other services first, then run: sudo ufw enable"
  fi
fi

say "5/6 Models"
MODEL=$(grep -E '^MODEL_NAME=' .env 2>/dev/null | cut -d= -f2- || true)
MODEL=${MODEL:-qwen3.5:4b}
ollama pull "$MODEL"
ollama pull bge-m3

say "6/6 Configuration"
if [ ! -f .env ]; then
  cp .env.example .env
  sed -i "s/^ADMIN_TOKEN=.*/ADMIN_TOKEN=$(openssl rand -hex 24)/" .env
  sed -i "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 16)/" .env
  echo ".env created with random ADMIN_TOKEN and POSTGRES_PASSWORD. Fill in Telegram/WhatsApp/Bitrix24 later."
fi

echo
echo "Next steps:"
echo "  docker compose up -d --build"
echo "  docker compose run --rm api leadagent ingest /app/kb"
echo "  docker compose run --rm api leadagent check"
echo "  bash deploy/smoke_test.sh"
