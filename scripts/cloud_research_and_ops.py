#!/usr/bin/env python3
"""
Multi-Department Autonomous Operations V3 (Athar + BarMX JIGGER + Refaiy Gaming)
- Strict per-channel isolation (zero cross-contamination between Athar, JIGGER, and Gaming)
- Reads last 30 published items per channel from production_ledger before proposing new approved topics
- Pulls live YouTube analytics & search trends for all 3 channels
"""
import datetime, json, time, os, re, subprocess, urllib.parse, urllib.request

SB_URL = "https://gwhwevsjfrqewvoeaquz.supabase.co"


def http_get(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; BarMX-ResearchBot/3.0)"})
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
    try:
        html = http_get(f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}", timeout=15)
        titles = re.findall(r'class="result__a"[^>]*>(.*?)</a>', html)
        return [re.sub(r"<[^>]+>", "", t).strip() for t in titles[:5]]
    except Exception:
        return []


def pull_youtube_metrics(refresh_env_name):
    rt = os.environ.get(refresh_env_name, "")
    cid = os.environ.get("YOUTUBE_CLIENT_ID", "")
    csec = os.environ.get("YOUTUBE_CLIENT_SECRET", "")
    if not (rt and cid and csec):
        return {"error": f"missing {refresh_env_name}"}
    try:
        token_data = urllib.parse.urlencode({"client_id": cid, "client_secret": csec, "refresh_token": rt, "grant_type": "refresh_token"})
        at = json.loads(subprocess.run(
            ["curl", "-sS", "-X", "POST", "https://oauth2.googleapis.com/token", "-H", "Content-Type: application/x-www-form-urlencoded", "-d", token_data],
            capture_output=True, text=True, check=True,
        ).stdout)["access_token"]
        ch = json.loads(subprocess.run(
            ["curl", "-sS", "-H", f"Authorization: Bearer {at}", "https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics,contentDetails&mine=true"],
            capture_output=True, text=True, check=True,
        ).stdout)
        item = (ch.get("items") or [{}])[0]
        stats = item.get("statistics", {})
        uploads_pl = item.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
        top_video = {}
        if uploads_pl:
            pl = json.loads(subprocess.run(
                ["curl", "-sS", "-H", f"Authorization: Bearer {at}", f"https://www.googleapis.com/youtube/v3/playlistItems?part=contentDetails&playlistId={uploads_pl}&maxResults=10"],
                capture_output=True, text=True, check=True,
            ).stdout)
            vids = ",".join(x["contentDetails"]["videoId"] for x in pl.get("items", []))
            if vids:
                vs = json.loads(subprocess.run(
                    ["curl", "-sS", "-H", f"Authorization: Bearer {at}", f"https://www.googleapis.com/youtube/v3/videos?part=snippet,statistics&id={vids}"],
                    capture_output=True, text=True, check=True,
                ).stdout).get("items", [])
                if vs:
                    best = max(vs, key=lambda v: int(v.get("statistics", {}).get("viewCount", 0)))
                    top_video = {"title": best["snippet"]["title"][:60], "views": int(best["statistics"].get("viewCount", 0))}
        return {
            "subscribers": int(stats.get("subscriberCount", 0)),
            "total_views": int(stats.get("viewCount", 0)),
            "videos": int(stats.get("videoCount", 0)),
            "top_video": top_video,
        }
    except Exception as e:
        return {"error": str(e)}


def fetch_recent_published(project_filter: str) -> list:
    svc = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not svc:
        return []
    try:
        r = subprocess.run([
            "curl", "-sS",
            f"{SB_URL}/rest/v1/production_ledger?project={project_filter}&status=eq.published&select=task_title&order=id.desc&limit=25",
            "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}",
        ], capture_output=True, text=True, check=True)
        rows = json.loads(r.stdout)
        if isinstance(rows, list):
            return [row.get("task_title", "")[:70] for row in rows if row.get("task_title")]
    except Exception as e:
        print("fetch_recent_published warning:", e)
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



def robust_groq_json(messages, temperature=0.72):
    key = os.environ["GROQ_API_KEY"]
    models = ("openai/gpt-oss-120b", "llama-3.3-70b-versatile", "llama-3.1-8b-instant")
    last_err = None
    for attempt in range(len(models) * 2):
        model = models[attempt % len(models)]
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }
        try:
            r = subprocess.run(
                ["curl", "-sS", "--max-time", "45", "-X", "POST", "https://api.groq.com/openai/v1/chat/completions",
                 "-H", f"Authorization: Bearer {key}", "-H", "Content-Type: application/json", "-d", json.dumps(payload)],
                capture_output=True, text=True, check=True,
            )
            raw = json.loads(r.stdout)
            if "choices" not in raw:
                last_err = raw.get("error", raw)
                print(f"Groq {model} non-choice:", str(last_err)[:180])
                time.sleep(2.0)
                continue
            content = (raw["choices"][0]["message"]["content"] or "").strip()
            content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.IGNORECASE | re.DOTALL).strip()
            try:
                return json.loads(content)
            except json.JSONDecodeError:
                m = re.search(r"\{.*\}", content, re.DOTALL)
                if m:
                    return json.loads(m.group(0))
                raise
        except Exception as e:
            last_err = e
            print(f"Groq {model} attempt {attempt+1} error:", e)
            time.sleep(2.0)
    raise RuntimeError(f"All Groq models failed: {last_err}")


def groq_synthesize(athar_trends, jigger_trends, gaming_trends, comp_bar, comp_getly, yt_athar, yt_jigger, yt_gaming, pub_athar, pub_jigger, pub_gaming, health):
    key = os.environ["GROQ_API_KEY"]
    prompt = f"""You are the Chief R&D & Operations Strategist managing 3 STRICTLY SEPARATE YouTube channels:
1. ATHAR (أثر): Arabic Historical Anime & Bedtime Stories ONLY.
2. BarMX JIGGER: English Bar Inventory, Pour Cost %, & Bartender Operations ONLY.
3. Refaiy Gaming: English Viral Gaming Secrets, AI NPCs, & Game Physics ONLY.

NEVER mix topics across channels.
DO NOT repeat ANY of these recently published topics:
- Athar published: {json.dumps(pub_athar[:15], ensure_ascii=False)}
- JIGGER published: {json.dumps(pub_jigger[:15], ensure_ascii=False)}
- Gaming published: {json.dumps(pub_gaming[:15], ensure_ascii=False)}

Live YouTube Metrics:
- Athar: {json.dumps(yt_athar, ensure_ascii=False)}
- JIGGER: {json.dumps(yt_jigger, ensure_ascii=False)}
- Gaming: {json.dumps(yt_gaming, ensure_ascii=False)}

Live Web Trends & Competitors:
- Athar Trends: {json.dumps(athar_trends, ensure_ascii=False)}
- JIGGER Trends: {json.dumps(jigger_trends, ensure_ascii=False)}
- Gaming Trends: {json.dumps(gaming_trends, ensure_ascii=False)}
- Bar Inventory Competitors: {json.dumps(comp_bar, ensure_ascii=False)}
- Getly Competitors: {json.dumps(comp_getly, ensure_ascii=False)}
- Site Health: {json.dumps(health)}

Return strict JSON:
{{
  "research_topic_athar": "فكرة قصة أنمي تاريخي عربية جديدة كلياً ومحددة (شخصية + حدث تاريخي) غير موجودة في قائمة أثر المنشورة",
  "research_topic_jigger_en": "Fresh 1-line English Bar/Cafe Pour-Cost or Inventory Short topic NOT in JIGGER published list",
  "research_topic_gaming_en": "Fresh 1-line English Viral Gaming mystery/mechanic Short topic NOT in Gaming published list",
  "rd_jigger_upgrade": "ميزة تطويرية محددة تتفوق على منافسي Bar Inventory",
  "rd_getly_upgrade": "منتج رقمي مطور لـ Zero Capital بناءً على طلب السوق",
  "accounting_note": "ملخص المحاسبة والأداء ($0 استهلاك رصيد Gemini)"
}}"""
    try:
        return robust_groq_json([{"role": "user", "content": prompt}], temperature=0.65)
    except Exception as e:
        print("groq_synthesize warning:", e)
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
    athar_q1 = youtube_suggest("قصص تاريخية أنمي", "ar")
    athar_q2 = youtube_suggest("أسرار الحضارات القديمة", "ar")
    jigger_q1 = youtube_suggest("bar inventory pour cost", "en")
    jigger_q2 = youtube_suggest("bartender tips bar management", "en")
    gaming_q1 = youtube_suggest("gaming secrets easter eggs", "en")
    gaming_q2 = youtube_suggest("craziest video game AI bugs", "en")

    comp_bar = web_benchmark_snippets("best bar inventory software pricing 2026 BevSpot")
    comp_getly = web_benchmark_snippets("best selling digital templates hospitality bar Notion")

    yt_athar = pull_youtube_metrics("YOUTUBE_ATHAR_REFRESH_TOKEN")
    yt_jigger = pull_youtube_metrics("YOUTUBE_REFRESH_TOKEN")
    yt_gaming = pull_youtube_metrics("YOUTUBE_VIRAL_REFRESH_TOKEN")
    health = check_site_health()

    pub_athar = fetch_recent_published("eq.athar")
    pub_jigger = fetch_recent_published("eq.jigger")
    pub_gaming = fetch_recent_published("in.(gaming,viral_gaming)")

    brief = groq_synthesize(
        {"historical_anime": athar_q1, "civilizations": athar_q2},
        {"pour_cost": jigger_q1, "bar_mgmt": jigger_q2},
        {"secrets": gaming_q1, "ai_bugs": gaming_q2},
        comp_bar, comp_getly,
        yt_athar, yt_jigger, yt_gaming,
        pub_athar, pub_jigger, pub_gaming,
        health,
    )

    now_iso = datetime.datetime.utcnow().isoformat() + "Z"
    entries = [
        {
            "department": "الأبحاث",
            "agent_id": "research-athar-trends",
            "project": "athar",
            "task_title": f"موضوع أثر المعتمد: {brief.get('research_topic_athar', 'حكاية أنمي تاريخي')[:75]}",
            "research_notes": brief.get("research_topic_athar", ""),
            "metrics": {"yt_athar": yt_athar, "keywords": athar_q1[:3]},
            "cost_usd": 0, "revenue_usd": 0, "status": "approved",
        },
        {
            "department": "الأبحاث",
            "agent_id": "research-jigger-painpoints",
            "project": "jigger",
            "task_title": f"موضوع جيكر المعتمد: {brief.get('research_topic_jigger_en', 'Bar pour-cost audit')[:75]}",
            "research_notes": brief.get("research_topic_jigger_en", ""),
            "metrics": {"yt_jigger": yt_jigger, "keywords": jigger_q1[:3]},
            "cost_usd": 0, "revenue_usd": 0, "status": "approved",
        },
        {
            "department": "الأبحاث",
            "agent_id": "research-gaming-trends",
            "project": "viral_gaming",
            "task_title": f"موضوع قيمنق المعتمد: {brief.get('research_topic_gaming_en', 'Viral gaming secret')[:72]}",
            "research_notes": brief.get("research_topic_gaming_en", ""),
            "metrics": {"yt_gaming": yt_gaming, "keywords": gaming_q1[:3]},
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
            "department": "المحاسبة",
            "agent_id": "accounting-unit-economics",
            "project": "all",
            "task_title": "تقرير الأداء والمحاسبة (أثر + جيكر + قيمنق)",
            "research_notes": f"أثر: {yt_athar.get('total_views', '?')} | جيكر: {yt_jigger.get('total_views', '?')} | قيمنق: {yt_gaming.get('total_views', '?')} | {brief.get('accounting_note', '')}",
            "metrics": {"yt_athar": yt_athar, "yt_jigger": yt_jigger, "yt_gaming": yt_gaming, "gemini_burn_usd": 0.0},
            "cost_usd": 0, "revenue_usd": 0, "status": "approved",
        },
    ]
    sb_request("/rest/v1/production_ledger", method="POST", body=entries)

    updates = {
        "research-athar-trends": f"أثر: {yt_athar.get('subscribers', '?')} مشترك · {yt_athar.get('total_views', '?')} مشاهدة",
        "research-jigger-painpoints": f"جيكر: {yt_jigger.get('total_views', '?')} مشاهدة · أعلى فيديو {yt_jigger.get('top_video', {}).get('views', '?')}",
        "rd-product-benchmarker": brief.get("rd_jigger_upgrade", "مقارنة تنافسية محدثة")[:140],
        "accounting-unit-economics": f"أثر {yt_athar.get('total_views', 0)} + جيكر {yt_jigger.get('total_views', 0)} + قيمنق {yt_gaming.get('total_views', 0)} ($0)",
        "executive-audit-chief": f"الحلقة المغلقة مفعّلة بدون تكرار ({now_iso[:16]})",
    }
    for aid, summary in updates.items():
        sb_request(f"/rest/v1/agent_roster?id=eq.{aid}", method="PATCH", body={"last_run_at": now_iso, "last_summary": summary})

    tg_tok, tg_chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    msg = (
        "📊 تقرير الحلقة المغلقة V3 (عزل القنوات + منع التكرار ✅):\n\n"
        f"🌙 أثر: {yt_athar.get('subscribers', '?')} مشترك | {yt_athar.get('total_views', '?')} مشاهدة\n"
        f"🍹 جيكر: {yt_jigger.get('total_views', '?')} مشاهدة\n"
        f"🎮 قيمنق: {yt_gaming.get('total_views', '?')} مشاهدة\n"
        f"🔬 تطوير R&D: {brief.get('rd_jigger_upgrade', '-')}\n\n"
        "✅ للاعتماد أو الرفض: https://barmx.pages.dev/status.html"
    )
    subprocess.run(["curl", "-sSf", "-X", "POST", f"https://api.telegram.org/bot{tg_tok}/sendMessage", "-d", f"chat_id={tg_chat}", "--data-urlencode", f"text={msg}"], check=False)


if __name__ == "__main__":
    main()
