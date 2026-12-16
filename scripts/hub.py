#!/usr/bin/env python3
import os, sys, json, subprocess, urllib.request
from pathlib import Path

ENV_FILE = Path.home() / ".barmx_env"
if ENV_FILE.exists():
    for line in ENV_FILE.read_text().splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1); k = k.replace("export ", "").strip()
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

WEBHOOK = "https://gwhwevsjfrqewvoeaquz.supabase.co/functions/v1/command-center"
WORKFLOWS = {
    "1": ("أثر — شورتس يومي", "athar-shorts.yml"),
    "2": ("أثر — قصة طويلة", "athar-daily-story.yml"),
    "3": ("BarMX / JIGGER — ريلز وشورتس", "barmx-jigger-reels.yml"),
    "4": ("Refaiy Gaming — غيمينغ ومحتوى فيروسي", "viral-gaming-shorts.yml"),
    "5": ("العقل الذاتي — فحص وتشغيل", "autonomous-brain-cron.yml"),
}

def dispatch(wf: str):
    secret = os.getenv("CRON_SECRET", "")
    if not secret:
        sys.exit("❌ CRON_SECRET غير موجود في ~/.barmx_env")
    req = urllib.request.Request(
        WEBHOOK,
        data=json.dumps({"action": "dispatch_workflow", "workflow": wf}).encode(),
        headers={"Content-Type": "application/json", "x-cron-secret": secret}
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        print("🚀 رد الويب هوك:", r.read().decode())

if __name__ == "__main__":
    subprocess.run(["git", "-C", str(Path.home() / "jigger"), "pull", "origin", "main"], check=False)
    print("=== BarMX & Athar Unified Hub ===")
    for k, (name, wf) in WORKFLOWS.items():
        print(f"{k}) {name} ({wf})")
    ch = sys.argv[1] if len(sys.argv) > 1 else input("اختر المهمة (1-5): ").strip()
    if ch in WORKFLOWS:
        dispatch(WORKFLOWS[ch][1])
    else:
        print("❌ خيار غير صحيح")
