#!/usr/bin/env python3
"""
Multi-Department Autonomous Operations, Competitor Benchmarking (R&D) & Web Research Runner
"""
import datetime, json, os, re, subprocess, urllib.parse, urllib.request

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
    except Exception:
        return []


def web_benchmark_snippets(query):
    """Fetch real competitor/market snippets via DuckDuckGo HTML lite."""
    try:
        url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
        html = http_get(url, timeout=15)
        titles = re.findall(r'class="result__a"[^>]*>(.*?)</a>', html)
        clean = [re.sub(r"<[^>]+>", "", t).strip() for t in titles[:5]]
        return clean
    except Exception:
        return []


def check_site_health():
    urls = ["https://barmx.pages.dev/", "https://barmx.pages.dev/app.html", "https://barmx.pages.dev/status.html"]
    results = {}
    for u in urls:
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as r:
                results[u] = r.status
        except Exception as e:
            results[u] = str(e)
    return results


def groq_synthesize(athar_trends, jigger_trends, comp_bar, comp_getly, health):
    key = os.environ["GROQ_API_KEY"]
    prompt = f"""You are the Chief R&D & Operations Strategist.
Products:
1. BarMX JIGGER ($19/mo Pro, 2-mo free trial): Bar & cafe inventory, pour-cost, Bar Health Score, Smart Reorder.
2. Zero Capital (Getly.store): Digital products, bar/business templates & guides.
3. Athar (أثر): Arabic literary/philosophical/bedtime YouTube channel (2,400 subscribers).

Live Web Research & Competitor Benchmarks:
- Bar Inventory Competitors Search: {json.dumps(comp_bar, ensure_ascii=False)}
- Digital Products Competitors Search: {json.dumps(comp_getly, ensure_ascii=False)}
- Athar YouTube Arabic Trends: {json.dumps(athar_trends, ensure_ascii=False)}
- JIGGER YouTube English Trends: {json.dumps(jigger_trends, ensure_ascii=False)}
- Engineering Health: {json.dumps(health)}

Return strict JSON in Arabic:
{{
  "research_topic_athar": "أفضل موضوع قصة جديدة بناءً على البحث",
  "research_topic_jigger": "أفضل موضوع شورتس لجيكر بالإنجليزية",
  "rd_jigger_upgrade": "ميزة تطويرية محددة تتفوق على منافسي Bar Inventory (مثل BevSpot/Bar-i)",
  "rd_getly_upgrade": "منتج رقمي أو باقة مطورة لـ Zero Capital بناءً على طلب السوق",
  "commerce_note": "توصية تجارية لرفع المبيعات",
  "marketing_note": "خطوة تسويقية عملية اليوم",
  "accounting_note": "ملخص المحاسبة ($0 استهلاك رصيد Gemini)"
}}"""
    for model in ("openai/gpt-oss-120b", "llama-3.1-8b-instant"):
        payload = {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.55, "response_format": {"type": "json_object"}}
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
    comp_bar = web_benchmark_snippets("best bar inventory software pricing 2026 BevSpot")
    comp_getly = web_benchmark_snippets("best selling digital templates hospitality bar Notion")
    health = check_site_health()

    athar_trends = {"sleep_stories": athar_q1, "philosophy": athar_q2}
    jigger_trends = {"pour_cost": jigger_q1, "bar_mgmt": jigger_q2}
    brief = groq_synthesize(athar_trends, jigger_trends, comp_bar, comp_getly, health)

    now_iso = datetime.datetime.utcnow().isoformat() + "Z"
    entries = [
        {
            "department": "الأبحاث",
            "agent_id": "research-athar-trends",
            "project": "athar & jigger",
            "task_title": f"بحث ترند يوتيوب: {brief.get('research_topic_athar', 'قصص قبل النوم')[:75]}",
            "research_notes": json.dumps({"athar": athar_trends, "jigger": jigger_trends}, ensure_ascii=False),
            "metrics": {"athar_keywords": len(athar_q1) + len(athar_q2), "jigger_keywords": len(jigger_q1) + len(jigger_q2)},
            "cost_usd": 0, "revenue_usd": 0, "status": "approved",
        },
        {
            "department": "التطوير",
            "agent_id": "rd-product-benchmarker",
            "project": "jigger & getly",
            "task_title": "مقارنة تنافسية وتطوير المنتجات (R&D)",
            "research_notes": f"JIGGER: {brief.get('rd_jigger_upgrade', '')} | Getly: {brief.get('rd_getly_upgrade', '')}",
            "metrics": {"bar_competitors_checked": len(comp_bar), "getly_benchmarks_checked": len(comp_getly)},
            "cost_usd": 0, "revenue_usd": 0, "status": "pending_review",
        },
        {
            "department": "التجارة",
            "agent_id": "commerce-pricing-bundler",
            "project": "getly & jigger",
            "task_title": "تقرير التجارة والباقات",
            "research_notes": brief.get("commerce_note", "مراجعة باقات Zero Capital و BarMX Pro $19"),
            "metrics": {"pro_price_usd": 19, "trial_months": 2},
            "cost_usd": 0, "revenue_usd": 0, "status": "pending_review",
        },
        {
            "department": "البرمجة",
            "agent_id": "engineering-site-monitor",
            "project": "jigger",
            "task_title": "فحص صحة المنصات والأنظمة",
            "research_notes": json.dumps(health),
            "metrics": health,
            "cost_usd": 0, "revenue_usd": 0, "status": "approved",
        },
        {
            "department": "المحاسبة",
            "agent_id": "accounting-cost-tracker",
            "project": "all",
            "task_title": "دفتر المحاسبة وتكاليف التشغيل",
            "research_notes": brief.get("accounting_note", "تشغيل سحابي مجاني بالكامل ($0 رصيد Gemini)"),
            "metrics": {"gemini_credit_burn_usd": 0.0, "github_actions_cost_usd": 0.0},
            "cost_usd": 0, "revenue_usd": 0, "status": "approved",
        },
    ]
    sb_request("/rest/v1/production_ledger", method="POST", body=entries)

    updates = {
        "research-athar-trends": f"رصد {len(athar_q1)+len(athar_q2)} كلمة لأثر",
        "research-jigger-painpoints": f"رصد {len(jigger_q1)+len(jigger_q2)} كلمة لجيكر",
        "rd-product-benchmarker": brief.get("rd_jigger_upgrade", "مقارنة تنافسية محدثة")[:140],
        "commerce-pricing-bundler": brief.get("commerce_note", "نشط")[:140],
        "engineering-site-monitor": f"فحص المواقع: {sum(1 for v in health.values() if v == 200)}/{len(health)} متاحة (200 OK)",
        "accounting-cost-tracker": "تكلفة التشغيل $0.00 · مسجل بالدفتر",
        "executive-audit-chief": f"تقرير 17 موظف جاهز للمراجعة ({now_iso[:16]})",
    }
    for aid, summary in updates.items():
        sb_request(f"/rest/v1/agent_roster?id=eq.{aid}", method="PATCH", body={"last_run_at": now_iso, "last_summary": summary})

    tg_tok, tg_chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    msg = (
        "🏢 تقرير التطوير والأبحاث والمحاسبة (17 وكيلاً):

"
        f"🔬 تطوير JIGGER (R&D): {brief.get('rd_jigger_upgrade', '-')}
"
        f"🔬 تطوير Getly (R&D): {brief.get('rd_getly_upgrade', '-')}
"
        f"🔎 ترند أثر: {brief.get('research_topic_athar', '-')}
"
        f"💰 المحاسبة: تكلفة التشغيل $0.00

"
        "📊 للمراجعة والتشييك: https://barmx.pages.dev/status.html"
    )
    subprocess.run([
        "curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{tg_tok}/sendMessage",
        "-d", f"chat_id={tg_chat}", "-d", f"text={msg}",
    ], check=True)


if __name__ == "__main__":
    main()
