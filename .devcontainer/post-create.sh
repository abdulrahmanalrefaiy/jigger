#!/usr/bin/env bash
set -e
mkdir -p ~/kai-workspace
pip install --quiet --upgrade playwright requests || true
python3 -m playwright install chromium || true
if ! command -v cloudflared >/dev/null 2>&1; then
  curl -fsSL -o /tmp/cf.deb https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb && sudo dpkg -i /tmp/cf.deb && rm -f /tmp/cf.deb || true
fi
echo "OK: Captain Kai Desk ready! Run: bash .devcontainer/start-kai-desk.sh"
