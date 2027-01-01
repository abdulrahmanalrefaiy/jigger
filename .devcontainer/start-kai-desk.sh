#!/usr/bin/env bash
set -e
[ -f /usr/local/share/desktop-init.sh ] && /usr/local/share/desktop-init.sh >/dev/null 2>&1 || true
echo "noVNC: http://localhost:6080 (pass: kai)"
if command -v cloudflared >/dev/null 2>&1; then
  cloudflared tunnel --url http://localhost:6080
else
  echo "Use Codespaces Ports tab -> 6080 (Public)"
fi
