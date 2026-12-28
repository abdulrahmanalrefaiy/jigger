#!/usr/bin/env python3
"""Kai Termux Worker & Health Runner (pure stdlib, $0).

Usage:
  python3 scripts/kai_runner.py --check    # Quick HTTP health check across all endpoints
  python3 scripts/kai_runner.py --watch    # Poll decision_queue for source=kai_termux jobs
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ENDPOINTS = [
    "https://barmx.com/",
    "https://barmx.com/store",
    "https://barmx.com/ringfoods",
    "https://barmx.pages.dev/kai",
    "https://barmx.pages.dev/admin",
]

BLOCKED_PATTERNS = [
    r"\brm\s+-rf\b",
    r"\bsudo\b",
    r"\bmkfs\b",
    r"\bdd\s+if=",
    r"\bshutdown\b",
    r"\breboot\b",
    r"curl\s+.*\|\s*(sh|bash)",
    r"wget\s+.*\|\s*(sh|bash)",
    r">\s*/dev/",
]

SECRET_PATTERNS = [
    (r"gh[pousr]_[A-Za-z0-9]{20,}", "[REDACTED_GH]"),
    (r"gsk_[A-Za-z0-9]{20,}", "[REDACTED_GROQ]"),
    (r"sk-[A-Za-z0-9]{20,}", "[REDACTED_KEY]"),
    (r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}", "[REDACTED_JWT]"),
]

UA = "BarMX-Kai-Worker/1.0"


def redact(text: str) -> str:
    for pat, rep in SECRET_PATTERNS:
        text = re.sub(pat, rep, text)
    return text


def check_sites() -> int:
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    opener = urllib.request.build_opener(NoRedirect)
    ok = True
    for url in ENDPOINTS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with opener.open(req, timeout=15) as r:
                print(f"[OK] {r.status} {url}")
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 307, 308):
                print(f"[OK] {e.code} {url} -> {e.headers.get('Location', '')[:60]}")
            else:
                ok = False
                print(f"[ERR] {e.code} {url}")
        except Exception as exc:
            ok = False
            print(f"[ERR] {url} -> {exc}")
    return 0 if ok else 1


def sb_req(path: str, method: str = "GET", body=None):
    base = (os.environ.get("SUPABASE_URL") or "https://gwhwevsjfrqewvoeaquz.supabase.co").rstrip("/")
    key = (os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if not key:
        raise RuntimeError("Missing SUPABASE_SERVICE_ROLE_KEY in env")
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        f"{base}/rest/v1/{path}",
        data=data,
        method=method,
        headers={
            "apikey": key,
            **({"Authorization": f"Bearer {key}"} if key.startswith("eyJ") else {}),
            "Content-Type": "application/json",
            "Prefer": "return=representation",
            "User-Agent": UA,
        },
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        raw = r.read().decode("utf-8", "replace")
        return json.loads(raw) if raw.strip() else None


def notify_telegram(message: str) -> None:
    tok = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    chat = (os.environ.get("TELEGRAM_CHAT_ID") or "").split(",")[0].strip()
    if not tok or not chat:
        return
    try:
        data = urllib.parse.urlencode({
            "chat_id": chat,
            "text": redact(message)[:3900],
            "disable_web_page_preview": "true",
        }).encode("utf-8")
        urllib.request.urlopen(
            urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage", data=data, method="POST"),
            timeout=15,
        ).read()
    except Exception as exc:
        print(f"[warn] telegram notify failed: {exc}")


def is_safe(cmd: str) -> bool:
    for pat in BLOCKED_PATTERNS:
        if re.search(pat, cmd, re.I):
            return False
    return True


def watch_loop(interval: int = 8) -> None:
    print(f"Kai Termux Worker listening for kai_termux jobs every {interval}s (Ctrl+C to stop)...")
    while True:
        try:
            jobs = sb_req("decision_queue?source=eq.kai_termux&status=eq.pending&order=id.asc&limit=5") or []
            for job in jobs:
                jid = job.get("id")
                title = str(job.get("title") or "Termux job")
                cmd = str(job.get("description") or "").strip()
                print(f"\n[job {str(jid)[:8]}] {title}\n  $ {cmd}")
                if not cmd or not is_safe(cmd):
                    note = f"⛔ مرفوض (أمر غير مسموح بأمان Worker): {title}"
                    sb_req(f"decision_queue?id=eq.{urllib.parse.quote(str(jid))}", "PATCH", {"status": "rejected", "rationale": note})
                    notify_telegram(note)
                    continue
                try:
                    res = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=90)
                    out = redact((res.stdout or "") + (("\nERR:\n" + res.stderr) if res.stderr else "")).strip()
                    status = "approved" if res.returncode == 0 else "rejected"
                    msg = f"🖥️ Termux ({'✅' if res.returncode == 0 else '❌'} rc={res.returncode}): {title}\n\n{out[:2800] or '(no output)'}"
                    sb_req(f"decision_queue?id=eq.{urllib.parse.quote(str(jid))}", "PATCH", {"status": status, "rationale": msg[:1000]})
                    print(msg)
                    notify_telegram(msg)
                except subprocess.TimeoutExpired:
                    msg = f"⏱️ انتهت مهلة الأمر (90s): {title}"
                    sb_req(f"decision_queue?id=eq.{urllib.parse.quote(str(jid))}", "PATCH", {"status": "rejected", "rationale": msg})
                    notify_telegram(msg)
        except KeyboardInterrupt:
            print("\nStopped.")
            return
        except Exception as exc:
            print(f"[poll error] {exc}")
        time.sleep(interval)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="Run HTTP health check")
    ap.add_argument("--watch", action="store_true", help="Poll Supabase for kai_termux jobs")
    ap.add_argument("--interval", type=int, default=8, help="Poll interval seconds")
    args = ap.parse_args()
    if args.watch:
        watch_loop(args.interval)
        return 0
    return check_sites()


if __name__ == "__main__":
    sys.exit(main())
