#!/usr/bin/env python3
"""
BarMX / JIGGER — Interactive Autonomous AI Manager (Termux CLI)
Run: python3 scripts/manager_agent.py [--audit] [--notify]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import py_compile
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TG_WEBHOOK = os.getenv(
    "TELEGRAM_WEBHOOK_URL",
    "https://gwhwevsjfrqewvoeaquz.supabase.co/functions/v1/notify-telegram",
)
CORE_SCRIPTS = [
    "scripts/upload_approved.py",
    "scripts/agent_debate.py",
    "scripts/publish_to_hub.py",
    "scripts/fetch_yt_stats.py",
    "scripts/trend_planner.py",
    "scripts/cloud_athar_story.py",
    "scripts/cloud_athar_short.py",
    "scripts/cloud_jigger_reel.py",
    "scripts/cloud_viral_short.py",
]
LIVE_ENDPOINTS = [
    ("BarMX Home", "https://barmx.com"),
    ("BarMX Admin", "https://barmx.com/admin"),
    ("Tools Subdomain", "https://tools.barmx.com"),
    ("Telegram Notify", TG_WEBHOOK),
    ("Telegram Callback", "https://gwhwevsjfrqewvoeaquz.supabase.co/functions/v1/telegram-callback"),
]
DANGEROUS_CMD_PATTERNS = [
    r"\brm\s+-[a-z]*r",
    r"\bgit\s+push\s+--force\b",
    r"\bgit\s+reset\s+--hard\b",
    r"\bdrop\s+table\b",
    r"\btruncate\s+table\b",
    r"\bchmod\s+777\b",
    r"\bsudo\b",
    r"curl.*\|\s*(sh|bash)",
    r"wget.*\|\s*(sh|bash)",
    r"\.env\b",
    r"secret|token|api[_-]?key",
]
PROTECTED_PATHS = {
    "index.html",
    "admin.html",
    "app.html",
    "barmx-theme.css",
    ".github/workflows",
    "supabase",
}
APPROVED_MARKERS = re.compile(r"\b(approved|ok|active)\b|موافق|معتمد|\[x\]", re.IGNORECASE)


def http_status(url: str, timeout: int = 8) -> str:
    req = urllib.request.Request(url, method="GET", headers={"User-Agent": "BarMX-Manager-Agent/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return f"HTTP {resp.status}"
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}"
    except Exception as e:
        return f"ERR ({e.__class__.__name__})"


def send_telegram(message: str) -> bool:
    if not TG_WEBHOOK:
        return False
    payload = json.dumps({"text": message[:3800], "message": message[:3800]}).encode("utf-8")
    req = urllib.request.Request(
        TG_WEBHOOK,
        data=payload,
        method="POST",
        headers={"Content-Type": "application/json", "User-Agent": "BarMX-Manager-Agent/2.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            ok = 200 <= resp.status < 300
            if ok:
                print("📨 [Telegram] Notification sent.")
            return ok
    except Exception as e:
        print(f"⚠️ [Telegram] Failed to send: {e}")
        return False


def parse_master_plans() -> list[dict]:
    plan_file = REPO_ROOT / "docs" / "MASTER_PLAN.md"
    if not plan_file.exists():
        return []
    text = plan_file.read_text(encoding="utf-8", errors="ignore")
    matches = list(re.finditer(r"(PLAN-\d+)", text, re.IGNORECASE))
    plans: list[dict] = []
    seen = set()
    for i, m in enumerate(matches):
        pid = m.group(1).upper()
        if pid in seen:
            continue
        seen.add(pid)
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else min(len(text), start + 600)
        chunk = text[start:end].strip()
        first_line = chunk.splitlines()[0].strip(" #*-|")
        approved = bool(APPROVED_MARKERS.search(chunk[:350]))
        plans.append({"id": pid, "title": first_line[:90], "approved": approved, "raw": chunk[:1200]})
    return plans


def read_json_safe(rel_path: str) -> dict | list | None:
    p = REPO_ROOT / rel_path
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def run_audit(notify: bool = False) -> dict:
    print("\n================ BarMX AI Manager — Live Audit ================")
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    print(f"Repo: {REPO_ROOT} | Time: {now}\n")

    script_ok, script_err = [], []
    for rel in CORE_SCRIPTS:
        p = REPO_ROOT / rel
        if not p.exists():
            script_err.append((rel, "MISSING"))
            continue
        try:
            py_compile.compile(str(p), doraise=True)
            script_ok.append(rel)
        except py_compile.PyCompileError as e:
            script_err.append((rel, str(e.msg)))

    print(f"Scripts py_compile: ✅ {len(script_ok)} OK | ❌ {len(script_err)} issues")
    for rel, err in script_err:
        print(f"  - ❌ {rel}: {err}")

    ready = read_json_safe("data/ready_videos.json")
    ready_count = len(ready.get("videos", [])) if isinstance(ready, dict) else (len(ready) if isinstance(ready, list) else -1)
    queue = read_json_safe("data/content_queue.json")
    queue_count = len(queue.get("items", queue.get("queue", []))) if isinstance(queue, dict) else (len(queue) if isinstance(queue, list) else -1)
    yt = read_json_safe("data/yt_stats.json")
    yt_sources = []
    if isinstance(yt, dict):
        chans = yt.get("channels", [])
        if isinstance(chans, list):
            yt_sources = [c.get("source", "?") for c in chans if isinstance(c, dict)]
        elif isinstance(chans, dict):
            yt_sources = [v.get("source", "?") for v in chans.values() if isinstance(v, dict)]

    print("\nData JSONs:")
    print(f"  - data/ready_videos.json: {ready_count} videos" + (" (⚠️ wire publish_to_hub.py into channel workflows)" if ready_count == 0 else ""))
    print(f"  - data/content_queue.json: {queue_count} queued items")
    print(f"  - data/yt_stats.json: sources={yt_sources}" + (" (⚠️ run BarMX YouTube Analytics workflow)" if any(s == "unconfigured" for s in yt_sources) else ""))

    print("\nLive Endpoints (GET):")
    endpoint_results = {}
    for name, url in LIVE_ENDPOINTS:
        st = http_status(url)
        endpoint_results[name] = st
        icon = "✅" if st.startswith(("HTTP 2", "HTTP 3", "HTTP 405")) else ("⏳" if st == "HTTP 404" else "❌")
        print(f"  - {icon} {name}: {st}")

    plans = parse_master_plans()
    approved_plans = [p for p in plans if p["approved"]]
    pending_plans = [p for p in plans if not p["approved"]]
    print(f"\nMASTER_PLAN.md: {len(plans)} total | ✅ {len(approved_plans)} approved | ⏳ {len(pending_plans)} pending")
    for p in plans:
        badge = "✅ APPROVED" if p["approved"] else "⏳ PENDING"
        print(f"  - [{badge}] {p['id']}: {p['title']}")

    print("===============================================================\n")
    summary = {
        "time": now,
        "scripts_ok": len(script_ok),
        "scripts_err": script_err,
        "ready_videos": ready_count,
        "queued_trends": queue_count,
        "yt_sources": yt_sources,
        "endpoints": endpoint_results,
        "approved_plans": [p["id"] for p in approved_plans],
        "pending_plans": [p["id"] for p in pending_plans],
    }
    if notify:
        msg = (
            f"🤖 BarMX Manager Audit ({now})\n"
            f"Scripts OK: {len(script_ok)} | Errors: {len(script_err)}\n"
            f"Ready MP4s: {ready_count} | Queue: {queue_count}\n"
            f"YT sources: {yt_sources}\n"
            f"Endpoints: {endpoint_results}\n"
            f"Approved plans: {summary['approved_plans']}"
        )
        send_telegram(msg)
    return summary


def _post_json(url: str, headers: dict, body: dict, timeout: int = 35) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={**headers, "Content-Type": "application/json", "User-Agent": "BarMX-Manager-Agent/2.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def call_ai(messages: list[dict]) -> tuple[str, str]:
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key:
        try:
            data = _post_json(
                "https://api.groq.com/openai/v1/chat/completions",
                {"Authorization": f"Bearer {groq_key}"},
                {"model": os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"), "messages": messages, "temperature": 0.4},
            )
            return data["choices"][0]["message"]["content"], "groq"
        except Exception as e:
            print(f"⚠️ Groq fallback: {e}")

    or_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if or_key:
        try:
            data = _post_json(
                "https://openrouter.ai/api/v1/chat/completions",
                {"Authorization": f"Bearer {or_key}"},
                {"model": os.getenv("OPENROUTER_MODEL", "google/gemini-2.0-flash-001"), "messages": messages, "temperature": 0.4},
            )
            return data["choices"][0]["message"]["content"], "openrouter"
        except Exception as e:
            print(f"⚠️ OpenRouter fallback: {e}")

    gem_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gem_key:
        try:
            prompt_text = "\n\n".join(f"{m['role'].upper()}: {m['content']}" for m in messages)
            data = _post_json(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={gem_key}",
                {},
                {"contents": [{"parts": [{"text": prompt_text}]}]},
            )
            txt = data["candidates"][0]["content"]["parts"][0]["text"]
            return txt, "gemini"
        except Exception as e:
            print(f"⚠️ Gemini fallback: {e}")

    return (
        "No AI API key detected in Termux environment. "
        "Set one of: export GROQ_API_KEY=..., export OPENROUTER_API_KEY=..., or export GEMINI_API_KEY=... "
        "(Local commands /audit, /plans, /build PLAN-XX, /read <file>, /push still work offline.)",
        "none",
    )


def enforce_risk_floor(action: dict) -> int:
    llm_risk = max(0, min(100, int(action.get("risk", 60))))
    atype = action.get("type", "")
    if atype == "run_cmd":
        cmd = action.get("cmd", "")
        for pat in DANGEROUS_CMD_PATTERNS:
            if re.search(pat, cmd, re.IGNORECASE):
                return max(llm_risk, 85)
        if re.search(r"\bgit\s+push\b", cmd):
            return max(llm_risk, 55)
    elif atype == "write_file":
        rel = str(action.get("path", "")).lstrip("./")
        for prot in PROTECTED_PATHS:
            if rel == prot or rel.startswith(prot + "/"):
                return max(llm_risk, 65)
        if rel.endswith(".env") or "secret" in rel.lower():
            return 95
    return llm_risk


def execute_action(action: dict) -> None:
    atype = action.get("type", "")
    reason = action.get("reason", "AI Manager proposed action")
    risk = enforce_risk_floor(action)

    print(f"\n🛡️ Proposed Action: {atype} | Risk: {risk}/100")
    print(f"   Reason: {reason}")
    if atype == "run_cmd":
        print(f"   Command: {action.get('cmd', '')}")
    elif atype == "write_file":
        print(f"   File: {action.get('path', '')} ({len(action.get('content', ''))} chars)")

    if risk >= 50:
        send_telegram(f"🚨 BarMX Manager APPROVAL REQUIRED (Risk {risk}/100)\nType: {atype}\nReason: {reason}")
        ans = input("⚠️ Risk >= 50%. Approve execution? [y/N]: ").strip().lower()
        if ans != "y":
            print("🛑 Blocked by owner.")
            return
    else:
        print("🟢 Risk < 50% — safe auto-execution enabled (Telegram will be notified).")

    if atype == "run_cmd":
        cmd = action.get("cmd", "")
        if not cmd:
            return
        res = subprocess.run(cmd, shell=True, cwd=str(REPO_ROOT), text=True, capture_output=True)
        if res.stdout:
            print(res.stdout[-2000:])
        if res.stderr:
            print(res.stderr[-1000:])
        send_telegram(f"🛠️ Manager executed (Risk {risk}/100, rc={res.returncode}):\n{cmd[:300]}\nReason: {reason}")
    elif atype == "write_file":
        rel = str(action.get("path", "")).lstrip("/")
        target = (REPO_ROOT / rel).resolve()
        if not str(target).startswith(str(REPO_ROOT.resolve())):
            print("🛑 Refused: path escapes repository root.")
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.copy2(target, target.with_suffix(target.suffix + ".bak"))
        target.write_text(action.get("content", ""), encoding="utf-8")
        if target.suffix == ".py":
            try:
                py_compile.compile(str(target), doraise=True)
                print(f"✅ Wrote & verified: {rel}")
            except py_compile.PyCompileError as e:
                print(f"❌ Syntax error in {rel}: {e.msg}")
                bak = target.with_suffix(target.suffix + ".bak")
                if bak.exists():
                    shutil.copy2(bak, target)
                    print("↩️ Restored backup.")
                return
        else:
            print(f"✅ Wrote: {rel}")
        send_telegram(f"📝 Manager updated `{rel}` (Risk {risk}/100)\nReason: {reason}")


def extract_action_block(text: str) -> dict | None:
    m = re.search(r"```action\s*(\{.*?\})\s*```", text, re.DOTALL)
    if not m:
        return None
    try:
        obj = json.loads(m.group(1))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def build_saas_plan(plan_id: str) -> None:
    plans = {p["id"]: p for p in parse_master_plans()}
    pid = plan_id.upper()
    if pid not in plans:
        print(f"❌ {pid} not found in docs/MASTER_PLAN.md.")
        return
    plan = plans[pid]
    if not plan["approved"]:
        print(f"🛑 {pid} is NOT approved in docs/MASTER_PLAN.md yet. Mark it APPROVED / موافق / [x] first.")
        send_telegram(f"⏳ Refused to build unapproved SaaS plan {pid} — waiting for owner approval in MASTER_PLAN.md.")
        return

    out_dir = REPO_ROOT / "saas_drafts" / pid.lower()
    out_dir.mkdir(parents=True, exist_ok=True)
    prompt = [
        {"role": "system", "content": "You are a senior SaaS architect. Output a concise Markdown MVP spec, architecture, data model, and next steps."},
        {"role": "user", "content": f"Build the MVP specification for approved plan {pid}:\n\n{plan['raw']}"},
    ]
    spec, provider = call_ai(prompt)
    readme = out_dir / "README.md"
    content = (
        f"# {pid} — {plan['title']}\n\n"
        f"- Status: APPROVED\n"
        f"- Generated: {dt.datetime.now().isoformat(timespec='seconds')}\n"
        f"- AI Provider: {provider}\n\n"
        f"{spec}\n"
    )
    readme.write_text(content, encoding="utf-8")
    print(f"✅ Created SaaS draft spec: {readme.relative_to(REPO_ROOT)}")
    send_telegram(f"🚀 Manager built approved SaaS draft for {pid}: saas_drafts/{pid.lower()}/README.md (provider={provider})")


def load_guardrails() -> str:
    p = REPO_ROOT / "docs" / "AI_GUARDRAILS.md"
    if p.exists():
        return p.read_text(encoding="utf-8", errors="ignore")[:3500]
    return ""


def build_system_prompt(audit_summary: dict) -> str:
    guardrails = load_guardrails()
    return (
        (guardrails + "\n\n") if guardrails else ""
    ) + (
        "You are the BarMX / JIGGER AI Manager running directly inside the owner's Termux terminal.\n"
        "Respond warmly, concisely, and directly in Arabic (use English only for code/paths/commands).\n"
        "Current live audit snapshot:\n"
        f"{json.dumps(audit_summary, ensure_ascii=False)}\n\n"
        "When a concrete local fix or file edit is warranted, append at most ONE fenced JSON block:\n"
        "```action\n"
        '{"type":"run_cmd","cmd":"...","risk":25,"reason":"..."}\n'
        "```\n"
        "or\n"
        "```action\n"
        '{"type":"write_file","path":"scripts/...","content":"...","risk":35,"reason":"..."}\n'
        "```\n"
        "Rules: Never fabricate results; never touch secrets; never build unapproved SaaS plans; "
        "assign honest risk scores (0-100). Actions < 50 auto-run + notify Telegram; >= 50 wait for owner approval."
    )


def interactive_loop() -> None:
    audit = run_audit(notify=False)
    history = [{"role": "system", "content": build_system_prompt(audit)}]
    print("Commands: /audit | /audit-tg | /plans | /build PLAN-XX | /read <path> | /paste | /push | /quit")

    while True:
        try:
            user_in = input("\nأنت > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nمع السلامة 👋")
            break
        if not user_in:
            continue
        if user_in in ("/quit", "/exit", "exit"):
            break
        if user_in == "/audit":
            audit = run_audit(notify=False)
            history[0]["content"] = build_system_prompt(audit)
            continue
        if user_in == "/audit-tg":
            audit = run_audit(notify=True)
            history[0]["content"] = build_system_prompt(audit)
            continue
        if user_in == "/plans":
            plans = parse_master_plans()
            if not plans:
                print("No PLAN-XX entries found in docs/MASTER_PLAN.md.")
            for p in plans:
                print(f"  - [{'APPROVED' if p['approved'] else 'PENDING'}] {p['id']}: {p['title']}")
            continue
        if user_in.startswith("/build "):
            build_saas_plan(user_in.split(maxsplit=1)[1])
            continue
        if user_in.startswith("/read "):
            rel = user_in.split(maxsplit=1)[1].strip()
            p = REPO_ROOT / rel
            if not p.exists():
                print(f"❌ File not found: {rel}")
                continue
            snippet = p.read_text(encoding="utf-8", errors="ignore")[:12000]
            history.append({"role": "user", "content": f"Attached file `{rel}`:\n```\n{snippet}\n```"})
            print(f"📎 Loaded {rel} ({len(snippet)} chars) into chat context.")
            continue
        if user_in == "/paste":
            print("Paste code/text below. Type a line with only EOF when done:")
            lines = []
            while True:
                ln = input()
                if ln == "EOF":
                    break
                lines.append(ln)
            user_in = "\n".join(lines)
            if not user_in.strip():
                continue
        if user_in == "/push":
            execute_action({
                "type": "run_cmd",
                "cmd": "git status -s && git add -A && git commit -m 'manager-agent: updates' && git push origin main",
                "risk": 60,
                "reason": "Owner requested commit & push to origin main",
            })
            continue

        history.append({"role": "user", "content": user_in})
        reply, provider = call_ai(history[-12:])
        print(f"\nالمدير ({provider}) >\n{reply}")
        history.append({"role": "assistant", "content": reply})

        action = extract_action_block(reply)
        if action:
            execute_action(action)


def main() -> None:
    parser = argparse.ArgumentParser(description="BarMX Interactive AI Manager")
    parser.add_argument("--audit", action="store_true", help="Run live audit and exit")
    parser.add_argument("--notify", action="store_true", help="Send audit summary to Telegram")
    args = parser.parse_args()
    if args.audit:
        run_audit(notify=args.notify)
    else:
        interactive_loop()


if __name__ == "__main__":
    main()


# === PERSONA_CINEMA_PATCH ===
def load_manager_persona():
    pf = Path("docs/MANAGER_PERSONA.md")
    return pf.read_text(encoding="utf-8").strip() if pf.exists() else ""

def load_cinema_snapshot():
    parts = []
    rf = Path("data/ready_films.json")
    if rf.exists():
        try:
            items = json.loads(rf.read_text(encoding="utf-8"))
            if isinstance(items, list) and items:
                top = items[0]
                parts.append(f"Cinema ready_films={len(items)} | latest='{top.get('title','')}' ({top.get('resolution','')}, {top.get('duration_sec',0)}s, {top.get('storage_provider','')}, ai={top.get('writer_provider','')})")
            else:
                parts.append("Cinema ready_films=0")
        except Exception:
            parts.append("Cinema ready_films=unreadable")
    else:
        parts.append("Cinema ready_films=not_created_yet")
    ep = Path("films/data/current_episode.json")
    if ep.exists():
        try:
            ed = json.loads(ep.read_text(encoding="utf-8"))
            parts.append(f"Current script='{ed.get('title','')}' scenes={len(ed.get('scenes',[]))} provider={ed.get('writer_provider','')}")
        except Exception:
            pass
    return "\n".join(parts)
