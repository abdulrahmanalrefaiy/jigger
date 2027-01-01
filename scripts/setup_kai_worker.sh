#!/usr/bin/env bash
set -euo pipefail

echo "=== 1. System packages ==="
sudo apt-get update -y
sudo apt-get install -y curl git jq python3 python3-venv python3-pip xvfb x11vnc novnc websockify

echo "=== 2. Docker (for Hermes Agent 64-bit container) ==="
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sh
  sudo usermod -aG docker "$USER" || true
fi

echo "=== 3. Playwright + Chromium ==="
python3 -m venv "$HOME/kai-worker-venv"
"$HOME/kai-worker-venv/bin/pip" install --upgrade pip playwright fastapi uvicorn
"$HOME/kai-worker-venv/bin/playwright" install chromium
"$HOME/kai-worker-venv/bin/playwright" install-deps chromium

echo "=== 4. Pull Hermes Agent official image ==="
sudo docker pull nousresearch/hermes-agent:stable || true

echo "DONE ✓ — Worker ready for live Chromium/noVNC & Hermes 64-bit."
echo "Start noVNC on port 6080 when running DISPLAY=:99 with x11vnc + websockify."
