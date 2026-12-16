#!/usr/bin/env python3
import os, sys, json, subprocess, urllib.request
from pathlib import Path

ENV_FILE = Path.home() / ".barmx_env"
if ENV_FILE.exists():
    for line in ENV_FILE.read_text().splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            k = k.replace("export ", "").strip()
            os.environ.setdefault(k, v.strip().strip('"').strip("'"))

WORKFLOWS = {
    "1": ("أثر — شورتس يومي", "athar-shorts.yml"),
    "2": ("أثر — قصة طويلة", "athar-daily-story.yml"),
    "3": ("BarMX / JIGGER — ريلز وشورتس", "barmx-jigger-reels.yml"),
    "4": ("Refaiy Gaming — غيمينغ ومحتوى فيروسي", "viral-gaming-shorts.yml"),
    "5": ("العقل الذاتي — فحص وتشغيل", "autonomous-brain-cron.yml"),
    "6": ("المتصفح المشترك — أونلاين/أوفلاين", "shared-browser.yml"),
}

def get_gh_token():
    tok = os.getenv("GITHUB_TOKEN", "").strip()
    if tok:
        return tok
    cred = Path.home() / ".git-credentials"
    if cred.exists():
        for line in cred.read_text().splitlines():
            if "github.com" in line and "@" in line:
                return line.split("://", 1)[1].split("@", 1)[0].split(":", 1)[1]
    return ""

def dispatch(wf: str):
    tok = get_gh_token()
    if not tok:
        sys.exit("❌ لم يتم العثور على GitHub Token في ~/.git-credentials")
    req = urllib.request.Request(
        f"https://api.github.com/repos/abdulrahmanalrefaiy/jigger/actions/workflows/{wf}/dispatches",
        data=json.dumps({"ref": "main"}).encode(),
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {tok}",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "BarMX-Hub"
        },
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        print(f"🚀 تم إطلاق {wf} بنجاح! (HTTP {r.status})")

if __name__ == "__main__":
    subprocess.run(["git", "-C", str(Path.home() / "jigger"), "pull", "origin", "main"], check=False)
    print("=== BarMX & Athar Unified Hub ===")
    for k, (name, wf) in WORKFLOWS.items():
        print(f"{k}) {name} ({wf})")
    ch = sys.argv[1] if len(sys.argv) > 1 else input("اختر المهمة (1-6): ").strip()
    if ch in WORKFLOWS:
        dispatch(WORKFLOWS[ch][1])
    else:
        print("❌ خيار غير صحيح")
