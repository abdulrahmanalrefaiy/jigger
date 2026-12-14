#!/usr/bin/env python3
"""
Multi-Department Autonomous Operations & Web Research Runner
Departments: Research, Commerce, Engineering, Marketing, Production, QA, Accounting, Executive Audit
Writes verified research briefs, site health, and accounting entries to Supabase `production_ledger` & `agent_roster`.
"""
import datetime, json, os, subprocess, urllib.parse, urllib.request

SB_URL = "https://gwhwevsjfrqewvoeaquz.supabase.co"


def http_get(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; BarMX-ResearchBot/1.0)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def youtube_suggest(query, hl="ar"):
    try:
        url = f"https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&hl={hl}&q={urllib.parse.quote(query)}"
        data = json.loads(http_get(url))
        return data[1][:6] if isinstance(data, list) and len(data) > 1 else []
    except Exception as e:
        return [f"suggest_err:{e}"]


def check_site_health():
    urls = ["https://barmx.pages.dev/", "https://barmx.pages.dev/app.html", "https://barmx.pages.dev/status.html"]
    results = {}
    for u in urls:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                results[u] = r.status
        except Exception as e:
            results[u] = str(e)
    return results


def groq_synthesize(athar_trends, jigger_trends, health):
    key = os.environ["GROQ_API_KEY"]
    prompt = f"""You are the Multi-Department Operations Chief for an ecosystem with 4 pillars:
1. Athar (أثر): Arabic literary/philosophical/bedtime storytelling YouTube channel (2,400 subscribers).
2. BarMX JIGGER: Bar & cafe inventory SaaS ($19/mo Pro, 2-month free trial) at barmx.pages.dev + English Shorts channel.
3. Zero Capital: Digital products store on Getly.store.

Live Web Research just gathered:
- Athar YouTube Arabic Trends: {json.dumps(athar_trends, ensure_ascii=False)}
- JIGGER YouTube English Trends: {json.dumps(jigger_trends, ensure_ascii=False)}
- Engineering Site Health: {json.dumps(health)}

Return strict JSON with 5 concise, actionable department briefs (in Arabic for Athar/Accounting/Commerce/Engineering/Marketing):
{{
  "research_topic_athar": "أفضل موضوع قصة جديدة مقترح بناءً على البحث",
  "research_topic_jigger": "أفضل موضوع شورتس جديد لجيكر بالإنجليزية بناءً على البحث",
  "commerce_note": "توصية تجارية سريعة لمتجر Getly و BarMX Pro",
  "marketing_note": "خطوة تسويقية عملية لرفع التحويلات اليوم",
  "engineering_note": "حالة المواقع والأنظمة التقنية",
  "accounting_note": "ملخص المحاسبة والتكاليف ($0 استهلاك رصيد Gemini)"
}}"""
    for model in ("openai/gpt-oss-120b", "llama-3.1-8b-instant"):
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.5,
            "response_format": {"type": "json_object"},
        }
        r = subprocess.run(
            ["curl", "-sS", "-X", "POST", "https://api.groq.com/openai/v1/chat/completions",
             "-H", f"Authorization: Bearer {key}", "-H", "Content-Type: application/json", "-d", json.dumps(payload)],
            capture_output=True, text=True, check=True,
        )
        raw = json.loads(r.stdout)
        if "choices" in raw:
            return json.loads(raw["choices"][0]["message"]["content"])
    return {}


def sb_request(path, method="POST", body=None):
    svc = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    cmd = [
        "curl", "-sS", "-X", method, f"{SB_URL}{path}",
        "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}",
        "-H", "Content-Type: application/json", "-H", "Prefer: return=minimal",
    ]
    if body is not None:
        cmd += ["-d", json.dumps(body, ensure_ascii=False)]
    subprocess.run(cmd, check=True)


def main():
    athar_q1 = youtube_suggest("قصص قبل النوم", "ar")
    athar_q2 = youtube_suggest("فلسفة قبل النوم", "ar")
    jigger_q1 = youtube_suggest("bar inventory pour cost", "en")
    jigger_q2 = youtube_suggest("bartender tips bar management", "en")
    health = check_site_health()

    athar_trends = {"sleep_stories": athar_q1, "philosophy": athar_q2}
    jigger_trends = {"pour_cost": jigger_q1, "bar_mgmt": jigger_q2}
    brief = groq_synthesize(athar_trends, jigger_trends, health)

    now_iso = datetime.datetime.utcnow().isoformat() + "Z"
    entries = [
        {
            "department": "الأبحاث",
            "agent_id": "research-intel-agent",
            "project": "athar & jigger",
            "task_title": f"بحث ترند يوتيوب: {brief.get('research_topic_athar', 'قصص قبل النوم')[:80]}",
            "research_notes": json.dumps({"athar": athar_trends, "jigger": jigger_trends}, ensure_ascii=False),
            "metrics": {"athar_keywords": len(athar_q1) + len(athar_q2), "jigger_keywords": len(jigger_q1) + len(jigger_q2)},
            "cost_usd": 0,
            "revenue_usd": 0,
            "status": "approved",
        },
        {
            "department": "التجارة",
            "agent_id": "commerce-agent",
            "project": "getly & jigger",
            "task_title": "تقرير التجارة والباقات",
            "research_notes": brief.get("commerce_note", "مراجعة باقات Zero Capital و BarMX Pro $19"),
            "metrics": {"pro_price_usd": 19, "trial_months": 2},
            "cost_usd": 0,
            "revenue_usd": 0,
            "status": "pending_review",
        },
        {
            "department": "البرمجة",
            "agent_id": "engineering-cto-agent",
            "project": "jigger",
            "task_title": "فحص صحة المنصات والأنظمة",
            "research_notes": brief.get("engineering_note", json.dumps(health)),
            "metrics": health,
            "cost_usd": 0,
            "revenue_usd": 0,
            "status": "approved",
        },
        {
            "department": "التسويق",
            "agent_id": "marketing-growth-agent",
            "project": "jigger & athar",
            "task_title": f"خطة النمو والتحويل: {brief.get('research_topic_jigger', 'Shorts CTA')[:70]}",
            "research_notes": brief.get("marketing_note", "تحويل مشاهدات الشورتس إلى barmx.pages.dev"),
            "metrics": {"email_cadence_min": 30},
            "cost_usd": 0,
            "revenue_usd": 0,
            "status": "pending_review",
        },
        {
            "department": "المحاسبة",
            "agent_id": "accounting-ledger-agent",
            "project": "all",
            "task_title": "دفتر المحاسبة وتكاليف التشغيل",
            "research_notes": brief.get("accounting_note", "تشغيل سحابي مجاني بالكامل ($0 رصيد Gemini)"),
            "metrics": {"gemini_credit_burn_usd": 0.0, "github_actions_cost_usd": 0.0},
            "cost_usd": 0,
            "revenue_usd": 0,
            "status": "approved",
        },
    ]
    sb_request("/rest/v1/production_ledger", method="POST", body=entries)

    updates = {
        "research-intel-agent": f"رصد {len(athar_q1)+len(athar_q2)+len(jigger_q1)+len(jigger_q2)} كلمة مفتاحية رائجة",
        "commerce-agent": brief.get("commerce_note", "نشط")[:140],
        "engineering-cto-agent": f"فحص المواقع: {sum(1 for v in health.values() if v == 200)}/{len(health)} متاحة (200 OK)",
        "marketing-growth-agent": brief.get("marketing_note", "نشط")[:140],
        "accounting-ledger-agent": "رصيد التشغيل $0 · كل المعاملات مسجلة",
        "executive-audit-agent": f"تحديث دوري جاهز للمراجعة ({now_iso[:16]})",
    }
    for aid, summary in updates.items():
        sb_request(f"/rest/v1/agent_roster?id=eq.{aid}", method="PATCH", body={"last_run_at": now_iso, "last_summary": summary})

    tg_tok, tg_chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    msg = (
        "🏢 تقرير فريق العمل والمحاسبة (للمراجعة فقط):\n\n"
        f"🔎 الأبحاث (أثر 2,400 مشترك): {brief.get('research_topic_athar', '-')}\n"
        f"🔎 الأبحاث (جيكر): {brief.get('research_topic_jigger', '-')}\n"
        f"🛒 التجارة: {brief.get('commerce_note', '-')}\n"
        f"💻 البرمجة: {sum(1 for v in health.values() if v == 200)}/{len(health)} مواقع 200 OK\n"
        f"📣 التسويق: {brief.get('marketing_note', '-')}\n"
        f"💰 المحاسبة: تكلفة التشغيل $0.00\n\n"
        "📊 لوحة المراجعة المباشرة: https://barmx.pages.dev/status.html"
    )
    subprocess.run([
        "curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{tg_tok}/sendMessage",
        "-d", f"chat_id={tg_chat}", "-d", f"text={msg}",
    ], check=True)
    print("Team ops & research cycle completed successfully.")


if __name__ == "__main__":
    main()
