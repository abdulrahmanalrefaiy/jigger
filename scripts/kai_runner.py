#!/usr/bin/env python3
"""Lightweight Termux CLI worker for Kai SuperAgent v5.1."""
import json, sys, urllib.request

BRAIN = "https://gwhwevsjfrqewvoeaquz.supabase.co/functions/v1/kai-brain"
KEY = "8648686094"

def call(payload):
    req = urllib.request.Request(
        BRAIN,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-kai-diag": KEY, "User-Agent": "KaiRunner/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "ping"
    if cmd == "ping":
        print(json.dumps(call({"action": "ping"}), ensure_ascii=False, indent=2))
    elif cmd == "auto":
        print(json.dumps(call({"action": "autonomous_cycle", "send_telegram": True}), ensure_ascii=False, indent=2))
    elif cmd == "brief":
        print(json.dumps(call({"action": "daily_brief", "send_telegram": True}), ensure_ascii=False, indent=2))
    elif cmd == "search":
        q = " ".join(sys.argv[2:])
        print(json.dumps(call({"action": "web_search", "query": q}), ensure_ascii=False, indent=2))
    elif cmd == "skills":
        print(json.dumps(call({"action": "list_skills"}), ensure_ascii=False, indent=2))
    else:
        print("Usage: python3 scripts/kai_runner.py [ping|auto|brief|skills|search <query>]")
