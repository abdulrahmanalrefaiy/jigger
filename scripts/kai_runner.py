#!/usr/bin/env python3
"""Kai 9000 lightweight runner: site health check, safe web fetch, and memory backup."""
import argparse, json, datetime, urllib.request, urllib.error
from pathlib import Path

UA = "Mozilla/5.0 (compatible; BarMX-Kai/1.0)"
BACKUP_DIR = Path("data/kai_backups")

SITES = [
    "https://barmx.com",
    "https://barmx.com/store",
    "https://barmx.com/ringfoods",
    "https://barmx.pages.dev",
    "https://barmx.pages.dev/kai",
]

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def check_sites() -> dict:
    opener = urllib.request.build_opener(NoRedirect)
    out = {}
    for u in SITES:
        try:
            r = opener.open(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=10)
            out[u] = {"status": r.status}
        except urllib.error.HTTPError as e:
            out[u] = {"status": e.code, "location": e.headers.get("Location", "")}
        except Exception as ex:
            out[u] = {"status": "ERR", "error": str(ex)}
    return out

def backup_local_state() -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S")
    snap = {
        "timestamp_utc": ts,
        "sites": check_sites(),
        "rules": [
            "Repo split: barmx-saas (barmx.com commercial) vs jigger (barmx.pages.dev Kai/YouTube)",
            "Latte Art: strict Pixabay tags filter (no forests/nature)",
            "Athar: warm Syrian/Levantine storytelling (no harsh Fusha)",
            "Groq: always send browser-like User-Agent + auto model fallback",
            "Security: zero API keys or GitHub PAT in browser localStorage",
        ],
    }
    out = BACKUP_DIR / f"kai_snapshot_{ts}.json"
    out.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--backup", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.check:
        print(json.dumps(check_sites(), ensure_ascii=False, indent=2))
    if args.backup or not args.check:
        path = backup_local_state()
        print(f"Backup saved: {path}")
