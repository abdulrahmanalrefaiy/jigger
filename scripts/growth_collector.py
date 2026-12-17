#!/usr/bin/env python3
"""Read-only Growth & Lead Collector for BarMX / JIGGER (runs alongside shared browser)."""
import csv, html, json, os, re, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT_DIR = Path("public/browser_state")
OUT_DIR.mkdir(parents=True, exist_ok=True)
LEADS_JSON = OUT_DIR / "leads.json"
LEADS_CSV = OUT_DIR / "leads.csv"
IDEAS_JSON = OUT_DIR / "ideas.json"

SEARCH_QUERIES = [
    "specialty coffee shop Beirut menu instagram",
    "independent cocktail bar Miami menu contact",
    "boutique cafe Dubai coffee shop menu",
    "independent coffee roaster Austin TX contact",
]
SKIP_DOMAINS = (
    "duckduckgo.com", "tripadvisor.", "yelp.", "facebook.com", "linkedin.com",
    "wikipedia.org", "reddit.com", "youtube.com", "tiktok.com", "google.com",
    "zomato.", "ubereats.", "doordash.", "grubhub.", "talabat.",
)

def http_get(url: str, timeout: int = 25) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; BarMX-GrowthCollector/1.0)"
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")

def groq_json(prompt: str, fallback):
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        return fallback
    try:
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=json.dumps({
                "model": "llama-3.3-70b-versatile",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.4,
                "max_tokens": 900,
            }).encode("utf-8"),
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            txt = json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"].strip()
        m = re.search(r"\{.*\}", txt, re.S)
        return json.loads(m.group(0)) if m else fallback
    except Exception:
        return fallback

def collect_site_ideas() -> dict:
    site_url = "https://barmx.pages.dev"
    try:
        page_text = http_get(f"https://r.jina.ai/{site_url}", timeout=35)[:5000]
    except Exception as e:
        page_text = f"Fetch error: {e}"
    now = datetime.now(timezone.utc).isoformat()
    prompt = (
        f"Analyze this live site content for JIGGER by BarMX ({site_url}):\n\n{page_text}\n\n"
        "Return ONLY valid JSON with:\n"
        '{"conversion_ideas": ["3 concrete quick wins to land the FIRST paid customer this week"], '
        '"reel_ideas": ["3 punchy 30s YouTube Shorts/Reels hooks tied to cafe/bar waste or pricing"], '
        '"offer_angle": "one sharp $29 mini-audit offer sentence"}'
    )
    data = groq_json(prompt, {
        "conversion_ideas": ["Add a clear $29 24-Hour Menu Cost Audit CTA above the fold"],
        "reel_ideas": ["How 15ml over-pour silently costs a bar $142 every week"],
        "offer_angle": "Get a 2-drink free margin audit from your public menu in 10 minutes.",
    })
    data["updated_at"] = now
    data["source_url"] = site_url
    IDEAS_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data

def parse_ddg_results(page_html: str) -> list:
    hits = []
    for m in re.finditer(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', page_html, re.S):
        raw_href, raw_title = m.group(1), m.group(2)
        parsed = urllib.parse.parse_qs(urllib.parse.urlparse(raw_href).query)
        url = parsed.get("uddg", [raw_href])[0]
        if not url.startswith("http"):
            continue
        low = url.lower()
        if any(s in low for s in SKIP_DOMAINS):
            continue
        title = re.sub(r"<[^>]+>", "", html.unescape(raw_title)).strip()[:100]
        hits.append({"name": title, "url": url.split("#")[0]})
    return hits

def collect_leads() -> list:
    existing = []
    if LEADS_JSON.exists():
        try:
            existing = json.loads(LEADS_JSON.read_text(encoding="utf-8"))
        except Exception:
            existing = []
    seen = {item.get("url", "").rstrip("/").lower() for item in existing}
    now = datetime.now(timezone.utc).isoformat()
    added = []
    for q in SEARCH_QUERIES:
        if len(added) >= 12:
            break
        try:
            ddg_url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(q)}"
            res_html = http_get(ddg_url, timeout=20)
            for hit in parse_ddg_results(res_html):
                key = hit["url"].rstrip("/").lower()
                if key in seen or not hit["name"]:
                    continue
                seen.add(key)
                aff_links = os.getenv("AFFILIATE_LINKS", "").strip()
                aff_line = f"\n\nP.S. If missed phone orders or peak-hour reservations are also costing you covers, check out RingFoods (AI phone agent for restaurants): {aff_links}" if aff_links else ""
                lead = {
                    "name": hit["name"],
                    "url": hit["url"],
                    "query": q,
                    "status": "new_draft",
                    "affiliate_links": aff_links,
                    "outreach_draft": (
                        f"Hey {hit['name']} team — I run JIGGER by BarMX (cost control for cafes & bars). "
                        "Happy to run a free 2-drink margin & pour-waste breakdown from your public menu—no signup needed. "
                        f"Want me to send it over?{aff_line}"
                    ),
                    "found_at": now,
                }
                existing.append(lead)
                added.append(lead)
                if len(added) >= 12:
                    break
        except Exception:
            continue
    existing = existing[-200:]
    LEADS_JSON.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    fields = ["found_at", "status", "name", "url", "query", "affiliate_links", "outreach_draft"]
    with LEADS_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for row in existing:
            w.writerow({k: row.get(k, "") for k in fields})
    return added

def notify(ideas: dict, added: list):
    tok, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not tok or not chat:
        return
    top_idea = (ideas.get("conversion_ideas") or ["—"])[0]
    msg = (
        f"📈 BarMX Growth Collector:\n"
        f"🎯 عملاء جدد (مسوّدات بدون إرسال): {len(added)}\n"
        f"💡 أفضل فكرة للموقع:\n{top_idea[:300]}\n"
        f"📁 public/browser_state/leads.csv & ideas.json"
    )
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{tok}/sendMessage",
        data=json.dumps({"chat_id": chat, "text": msg}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try: urllib.request.urlopen(req, timeout=15)
    except Exception: pass

if __name__ == "__main__":
    ideas = collect_site_ideas()
    added = collect_leads()
    notify(ideas, added)
    print(f"✅ Done: {len(added)} new leads, {len(ideas.get('conversion_ideas', []))} site ideas saved.")
