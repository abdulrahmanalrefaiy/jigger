#!/usr/bin/env bash
set -e
LOG_DIR="$HOME/.kai-logs"
mkdir -p "$LOG_DIR" "$HOME/kai-workspace"

# 1) Start desktop/noVNC if available
if [ -f /usr/local/share/desktop-init.sh ]; then
  nohup /usr/local/share/desktop-init.sh >"$LOG_DIR/desktop.log" 2>&1 &
fi

# 2) Start Kai Worker API (port 8787) in background
pkill -f "kai_worker.py" 2>/dev/null || true
nohup python3 "$(pwd)/.devcontainer/kai_worker.py" >"$LOG_DIR/worker.log" 2>&1 &
sleep 1

# 3) Start Cloudflare Quick Tunnels in background (survive terminal close)
if command -v cloudflared >/dev/null 2>&1; then
  pkill -f "cloudflared tunnel --url http://localhost:6080" 2>/dev/null || true
  pkill -f "cloudflared tunnel --url http://localhost:8787" 2>/dev/null || true
  nohup cloudflared tunnel --url http://localhost:6080 >"$LOG_DIR/novnc_tunnel.log" 2>&1 &
  nohup cloudflared tunnel --url http://localhost:8787 >"$LOG_DIR/worker_tunnel.log" 2>&1 &
  sleep 6
  NOVNC_URL=$(grep -oE 'https://[a-zA-Z0-9-]+\.trycloudflare\.com' "$LOG_DIR/novnc_tunnel.log" | tail -n 1)
  WORKER_URL=$(grep -oE 'https://[a-zA-Z0-9-]+\.trycloudflare\.com' "$LOG_DIR/worker_tunnel.log" | tail -n 1)
  echo "=== KAI DESK RUNNING IN BACKGROUND ==="
  echo "noVNC Live Browser : ${NOVNC_URL:-pending — check ~/.kai-logs/novnc_tunnel.log}"
  echo "Worker API URL     : ${WORKER_URL:-pending — check ~/.kai-logs/worker_tunnel.log}"
else
  echo "=== KAI DESK RUNNING (no cloudflared found) ==="
  echo "Use Codespaces Ports tab for 6080 (noVNC) and 8787 (Worker API)."
fi
echo "noVNC Password     : kai"
echo "Worker Token File  : $HOME/.kai_worker_token (run: cat ~/.kai_worker_token)"
echo "Logs               : $LOG_DIR"
