#!/usr/bin/env python3
"""BarMX AI Manager — Evidence-based Agent Debate & Decision Engine."""
import argparse, datetime, json, os, sys, urllib.error, urllib.request

UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
TG_DEFAULT = "https://gwhwevsjfrqewvoeaquz.supabase.co/functions/v1/notify-telegram"
PLAN_PATH = os.environ.get("MASTER_PLAN_PATH", "docs/MASTER_PLAN.md")
OUT_DIR = os.environ.get("DEBATE_OUT_DIR", "artifacts/debate")

CHECK_URLS = [
    ("BarMX Home", "https://barmx.com"),
    ("BarMX Admin", "https://barmx.com/admin"),
    ("BarMX Tools", "https://tools.barmx.com"),
    ("BarMX Pages", "https://barmx.pages.dev"),
]

def probe_url(label, url):
    req = urllib.request.Request(url, headers={"User-Agent": UA}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            body = r.read(4096)
            return {"label": label, "url": url, "status": r.status, "ok": 200 <= r.status < 400, "sample_bytes": len(body)}
    except urllib.error.HTTPError as e:
        return {"label": label, "url": url, "status": e.code, "ok": False, "error": str(e.reason)}
    except Exception as e:
        return {"label": label, "url": url, "status": 0, "ok": False, "error": str(e)[:120]}

def read_master_plan():
    if os.path.exists(PLAN_PATH):
        with open(PLAN_PATH, encoding="utf-8") as f:
            return f.read()[:12000]
    return ""

def call_llm_json(system_prompt, user_prompt):
    providers = []
    if os.environ.get("GROQ_API_KEY"):
        providers.append(("Groq", "https://api.groq.com/openai/v1/chat/completions", os.environ["GROQ_API_KEY"], "openai/gpt-oss-120b"))
    if os.environ.get("OPENROUTER_API_KEY"):
        providers.append(("OpenRouter", "https://openrouter.ai/api/v1/chat/completions", os.environ["OPENROUTER_API_KEY"], "meta-llama/llama-3.3-70b-instruct:free"))
    if os.environ.get("GEMINI_API_KEY"):
        providers.append(("Gemini", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", os.environ["GEMINI_API_KEY"], "gemini-2.5-flash"))
    if not providers:
        raise RuntimeError("No AI provider key configured")
    last_err = None
    for name, url, key, model in providers:
        payload = json.dumps({
            "model": model, "temperature": 0.25, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
        }).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}", "User-Agent": UA}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                parsed = json.loads(json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"])
                parsed["_provider"] = name
                return parsed
        except Exception as e:
            last_err = f"{name}: {e}"
    raise RuntimeError(f"All AI providers failed: {last_err}")

def fallback_decision(probes):
    broken = [p for p in probes if not p["ok"]]
    proposals = []
    for p in broken:
        proposals.append({
            "agent_role": "qa", "plan_ref": "PLAN-02" if "tools.barmx.com" in p["url"] else "INFRA",
            "title": f"إصلاح تعطل {p['label']} (HTTP {p['status']})",
            "hypothesis": f"الموقع {p['url']} لا يستجيب بنجاح ويخسّر زوار وثقة العملاء.",
            "evidence": f"فحص مباشر أعاد HTTP {p['status']} ({p.get('error', 'error')}).",
            "expected_impact": "استعادة الوصول الكامل وتحويل الزوار بدل صفحة خطأ.",
            "rollback_plan": "الرجوع لآخر إعداد DNS/Pages قبل التعديل.",
            "risk_score": 55, "need_validated": True, "manager_verdict": "needs_owner",
            "manager_reason": "عطل حقيقي موثق بفحص حي، لكن إصلاح ربط Cloudflare/DNS يحتاج اعتمادك.",
        })
    if not proposals:
        proposals.append({
            "agent_role": "growth", "plan_ref": "PLAN-01",
            "title": "لا توجد أعطال حرجة — انتظار خطة المالك للـ SaaS",
            "hypothesis": "كل المواقع الأساسية تستجيب بشكل سليم حالياً.",
            "evidence": "جميع الفحوصات أعادت HTTP 200.",
            "expected_impact": "تجنّب كتابة كود عشوائي غير مطلوب.",
            "rollback_plan": "لا يوجد تعديل.",
            "risk_score": 5, "need_validated": True, "manager_verdict": "reject",
            "manager_reason": "لا يوجد دليل على مشكلة جديدة ولا خطة SaaS مرفوعة للتنفيذ الآن.",
        })
    return {"summary_ar": "فحص مباشر تم بوضع الاحتياط المحلي.", "proposals": proposals, "_provider": "deterministic-fallback"}

def save_supabase(proposals, run_id):
    sb_url, sb_key = os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not sb_url or not sb_key:
        return False
    rows = [{
        "run_id": run_id, "agent_role": p.get("agent_role", "qa"),
        "title": str(p.get("title", ""))[:200], "hypothesis": str(p.get("hypothesis", "")),
        "evidence": str(p.get("evidence", "")), "expected_impact": str(p.get("expected_impact", "")),
        "rollback_plan": str(p.get("rollback_plan", "")), "risk_score": max(0, min(100, int(p.get("risk_score", 50)))),
        "manager_verdict": p.get("manager_verdict", "needs_owner"), "manager_reason": str(p.get("manager_reason", "")),
        "need_validated": bool(p.get("need_validated", False)),
    } for p in proposals]
    req = urllib.request.Request(
        f"{sb_url}/rest/v1/proposals_log", data=json.dumps(rows).encode("utf-8"),
        headers={"Content-Type": "application/json", "apikey": sb_key, "Authorization": f"Bearer {sb_key}", "Prefer": "return=minimal", "User-Agent": UA},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return 200 <= r.status < 300
    except Exception as e:
        print(f"[warn] Supabase insert failed: {e}", file=sys.stderr)
        return False

def send_telegram(text, run_id="", proposals=None):
    url = (os.environ.get("TELEGRAM_WEBHOOK_URL") or TG_DEFAULT)
    body = {"message": text, "text": text}
    if proposals:
        rows = []
        for idx, prop in enumerate(proposals[:3], 1):
            if prop.get("manager_verdict") == "needs_owner":
                rows.append([
                    {"text": f"✅ اعتمد #{idx}", "callback_data": f"approve:{run_id}:{idx}"},
                    {"text": f"❌ ارفض #{idx}", "callback_data": f"reject:{run_id}:{idx}"},
                    {"text": f"❓ اشرح #{idx}", "callback_data": f"explain:{run_id}:{idx}"},
                ])
        rows.append([{"text": "🌐 فتح اللوحة", "url": "https://barmx.com/admin"}])
        body["reply_markup"] = {"inline_keyboard": rows}
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json", "User-Agent": UA}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return 200 <= r.status < 300
    except Exception as e:
        print(f"[warn] Telegram notify failed: {e}", file=sys.stderr)
        return False

def format_digest(report, probes):
    lines = ["🧠 تقرير مجلس الوكلاء — مدير BarMX الذكي", f"التوقيت: {report['timestamp']} | المزوّد: {report['provider']}", "", "🌐 صحة المواقع:"]
    for p in probes:
        lines.append(f"{'✅' if p['ok'] else '🚨'} {p['label']}: HTTP {p['status']}")
    lines += ["", "📋 قرارات المجلس (الأعلى أولوية):"]
    for i, prop in enumerate(report["proposals"][:4], 1):
        v_ar = {"approve_auto": "⚡ قبول تلقائي", "needs_owner": "🛡️ بانتظار موافقتك", "reject": "⛔ مرفوض"}.get(prop.get("manager_verdict"), prop.get("manager_verdict"))
        lines.append(f"{i}. {prop.get('title')} [{prop.get('plan_ref', '-')}]")
        lines.append(f"   • {v_ar} | خطورة {prop.get('risk_score')}/100")
        lines.append(f"   • التبرير: {prop.get('manager_reason')}")
    lines += ["", "لوحة التحكم: https://barmx.com/admin"]
    return "\n".join(lines)


def send_email_report(subject, text_body, html_body):
    import smtplib
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart
    to_email = os.environ.get("OWNER_EMAIL", "abedrefaiy5@gmail.com")
    resend_key = os.environ.get("RESEND_API_KEY", "")
    if resend_key:
        req = urllib.request.Request(
            "https://api.resend.com/emails",
            data=json.dumps({
                "from": os.environ.get("RESEND_FROM", "BarMX Manager <onboarding@resend.dev>"),
                "to": [to_email], "subject": subject, "text": text_body, "html": html_body,
            }).encode("utf-8"),
            headers={"Authorization": f"Bearer {resend_key}", "Content-Type": "application/json", "User-Agent": UA},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return 200 <= r.status < 300
        except Exception as e:
            print(f"[warn] Resend email failed: {e}", file=sys.stderr)
    smtp_user, smtp_pass = os.environ.get("SMTP_USER", ""), os.environ.get("SMTP_PASS", "")
    if smtp_user and smtp_pass:
        msg = MIMEMultipart("alternative")
        msg["Subject"], msg["From"], msg["To"] = subject, smtp_user, to_email
        msg.attach(MIMEText(text_body, "plain", "utf-8"))
        msg.attach(MIMEText(html_body, "html", "utf-8"))
        try:
            with smtplib.SMTP_SSL(os.environ.get("SMTP_HOST", "smtp.gmail.com"), int(os.environ.get("SMTP_PORT", "465")), timeout=15) as srv:
                srv.login(smtp_user, smtp_pass)
                srv.sendmail(smtp_user, [to_email], msg.as_string())
            return True
        except Exception as e:
            print(f"[warn] SMTP email failed: {e}", file=sys.stderr)
    return False

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    os.makedirs(OUT_DIR, exist_ok=True)
    run_id = datetime.datetime.now(datetime.timezone.utc).strftime("debate-%Y%m%d-%H%M%S")
    probes = [probe_url(lbl, u) for lbl, u in CHECK_URLS]
    system_prompt = (
        "You are the strict, accountable AI Manager for Abdulrahman Al-Refaiy (BarMX / JIGGER / Zero Capital / Athar / AI Gaming). "
        "Your specialist agents (growth, saas, qa, content) pitch up to 4 proposals. "
        "1. NEVER propose or approve building a new SaaS unless it directly maps to a PLAN-XX item in docs/MASTER_PLAN.md AND states a real validated customer pain. "
        "2. Use youtube_350d_stats to audit post-publish performance, flag weak videos, propose hook/title/retention fixes inspired by top similar channels, and flag broken pipeline code. Reject vague cosmetic ideas. "
        "3. Score risk_score 0-100 (<50 low-risk reversible only; >=50 DNS, pricing, checkout, deleting, or SaaS feature builds -> MUST be needs_owner). "
        "4. Write all Arabic fields cleanly. "
        'Return JSON: {"summary_ar":"...","proposals":[{"agent_role":"qa|growth|saas|content","plan_ref":"PLAN-01|PLAN-02|INFRA|NONE","title":"...","hypothesis":"...","evidence":"...","expected_impact":"...","rollback_plan":"...","risk_score":50,"need_validated":true,"manager_verdict":"approve_auto|needs_owner|reject","manager_reason":"..."}]}'
    )
    user_prompt = json.dumps({"master_plan_md": read_master_plan(), "live_http_probes": probes, "date_utc": run_id, "youtube_350d_stats": (json.load(open("data/yt_stats.json", encoding="utf-8")) if os.path.exists("data/yt_stats.json") else {})}, ensure_ascii=False)
    try:
        result = call_llm_json(system_prompt, user_prompt)
    except Exception as e:
        print(f"[info] Fallback: {e}")
        result = fallback_decision(probes)
    for prop in result.get("proposals", []):
        score = max(0, min(100, int(prop.get("risk_score", 50))))
        prop["risk_score"] = score
        if prop.get("agent_role") == "saas" and not str(prop.get("plan_ref", "")).startswith("PLAN-"):
            prop["manager_verdict"] = "reject"
            prop["need_validated"] = False
            prop["manager_reason"] = "مرفوض تلقائياً: لا يُسمح ببناء SaaS خارج خطة المالك المعتمدة في MASTER_PLAN.md."
        elif score >= 50 and prop.get("manager_verdict") == "approve_auto":
            prop["manager_verdict"] = "needs_owner"
    report = {"run_id": run_id, "timestamp": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "provider": result.get("_provider", "unknown"), "summary_ar": result.get("summary_ar", ""), "probes": probes, "proposals": result.get("proposals", [])}
    with open(os.path.join(OUT_DIR, "latest_debate.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    digest = format_digest(report, probes)
    with open(os.path.join(OUT_DIR, "latest_debate.md"), "w", encoding="utf-8") as f:
        f.write(digest + "\n")
    print(digest)
    if not args.dry_run:
        sb_ok = save_supabase(report['proposals'], run_id)
        tg_ok = send_telegram(digest, run_id, report['proposals'])
        em_html = (
            '<div dir="rtl" style="font-family:Arial,sans-serif;line-height:1.7;background:#0f172a;color:#f8fafc;padding:20px;border-radius:12px">'
            + digest.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('\n', '<br>')
            + '<br><br><a href="https://barmx.com/admin" style="background:#f59e0b;color:#111;padding:10px 18px;border-radius:8px;text-decoration:none;font-weight:bold;margin-left:8px">فتح لوحة التحكم</a>'
            + '<a href="https://github.com/abdulrahmanalrefaiy/jigger/blob/main/docs/MASTER_PLAN.md" style="background:#334155;color:#fff;padding:10px 18px;border-radius:8px;text-decoration:none;font-weight:bold">خطة MASTER_PLAN</a></div>'
        )
        em_ok = send_email_report('تقرير مدير BarMX الذكي - ' + report['timestamp'], digest, em_html)
        print(f"\n[status] supabase={sb_ok} telegram={tg_ok} email={em_ok}")

if __name__ == "__main__":
    main()
