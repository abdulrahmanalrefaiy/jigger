#!/usr/bin/env bash
set -e
echo "=== Starting Captain Kai Live Browser Desk ==="
if [ -d /usr/local/share/desktop-init.sh ] || [ -f /usr/local/share/desktop-init.sh ]; then
  /usr/local/share/desktop-init.sh >/dev/null 2>&1 || true
fi
echo "1) Local noVNC Desktop: http://localhost:6080  (password: kai)"
echo "2) Starting free Cloudflare Quick Tunnel for Kai mobile app..."
if command -v cloudflared >/dev/null 2>&1; then
  echo "Copy the https://*.trycloudflare.com link below and paste it into Kai v14.0 -> 🌐 متصفح لايف"
  cloudflared tunnel --url http://localhost:6080
else
  echo "cloudflared not found — use the Codespaces Ports tab -> port 6080 (Set Visibility: Public) -> open URL."
fi
