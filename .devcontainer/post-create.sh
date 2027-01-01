#!/usr/bin/env bash
set -e
mkdir -p ~/kai-workspace
pip install --quiet --upgrade playwright requests || true
python3 -m playwright install chromium || true
if ! command -v cloudflared >/dev/null 2>&1; then
  curl -fsSL -o /tmp/cloudflared.deb https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb && sudo dpkg -i /tmp/cloudflared.deb && rm -f /tmp/cloudflared.deb || true
fi
echo "✅ Captain Kai Desk is ready! Run: bash .devcontainer/start-kai-desk.sh"
