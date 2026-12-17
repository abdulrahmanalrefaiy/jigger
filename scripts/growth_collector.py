#!/usr/bin/env python3
"""Upgraded Growth & Lead Collector for BarMX / JIGGER (multi-source + non-repeating AI ideas)."""
import csv
import html
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT_DIR = Path("public/browser_state")
OUT_DIR.mkdir(parents=True, exist_ok=True)
LEADS_JSON = OUT_DIR / "leads.json"
LEADS_CSV = OUT_DIR / "leads.csv"
IDEAS_JSON = OUT_DIR / "ideas.json"

SEARCH_QUERIES = [
    "specialty coffee shop Beirut menu contact",
    "independent cocktail bar Miami menu contact",
    "boutique cafe Dubai menu contact",
    "independent coffee roaster Austin TX contact",
    "wine bar London menu email contact",
    "craft cocktail lounge Lisbon menu contact",
]

SKIP_DOMAINS = (
    "duckduckgo.com", "bing.com", "microsoft.com", "tripadvisor.", "yelp.",
    "facebook.com", "instagram.com", "linkedin.com", "wikipedia.org",
    "reddit.com", "youtube.com", "tiktok.com", "google.com", "x.com",
    "twitter.com", "zomato.", "ubereats.", "doordash.", "grubhub.", "talabat.",
    "opentable.", "resy.", "timeout.", "eater.", "foursquare.",
)

BROWSER_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def http_get(url: str, timeout: int = 25) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": BROWSER_UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")


def strip_html(raw: str) -> str:
    raw = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
    raw = re.sub(r"<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(raw)).strip()


def groq_json(prompt: str, fallback: dict) -> tuple[dict, str]:
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        print("[growth_collector] GROQ_API_KEY missing -> using fallback")
        return fallback, "fallback_no_key"
    models = []
    try:
        mreq = urllib.request.Request(
            "https://api.groq.com/openai/v1/models",
            headers={"Authorization": f"Bearer {key}", "User-Agent": BROWSER_UA},
        )
        with urllib.request.urlopen(mreq, timeout=15) as mr:
            all_ids = [x["id"] for x in json.loads(mr.read().decode("utf-8")).get("data", []) if x.get("id")]
        skip_kw = ("whisper", "guard", "tts", "orpheus", "playai", "embed", "rerank", "vision", "prompt-guard")
        chat_ids = [mid for mid in all_ids if not any(k in mid.lower() for k in skip_kw)]
        chat_ids.sort(key=lambda mid: (0 if "70b" in mid or "versatile" in mid else 1 if "llama" in mid or "qwen" in mid or "gpt-oss" in mid else 2, mid))
        models = chat_ids[:4]
        print(f"[growth_collector] live Groq models: {models}")
    except Exception as e:
        print(f"[growth_collector] Groq /models failed: {type(e).__name__}: {e}")
    if not models:
        models = ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "llama-3.1-8b-instant"]
    for model in models:
        try:
            payload = json.dumps({
                "model": model,
                "messages": [
                    {"role": "system", "content": "Return ONLY a valid JSON object with no markdown fences."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.65,
                "max_tokens": 900,
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=payload,
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": BROWSER_UA},
            )
            with urllib.request.urlopen(req, timeout=30) as r:
                txt = json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"].strip()
            m = re.search(r"\{.*\}", txt, re.S)
            if m:
                parsed = json.loads(m.group(0))
                if isinstance(parsed, dict) and parsed.get("conversion_ideas"):
                    return parsed, f"groq:{model}"
        except urllib.error.HTTPError as e:
            print(f"[growth_collector] {model} HTTP {e.code}: {e.read().decode('utf-8', 'ignore')[:220]}")
        except Exception as e:
            print(f"[growth_collector] {model} error: {type(e).__name__}: {e}")
    return fallback, "fallback_error"


def load_previous_ideas() -> list[str]:
    if not IDEAS_JSON.exists():
        return []
    try:
        prev = json.loads(IDEAS_JSON.read_text(encoding="utf-8"))
        out = []
        for k in ("conversion_ideas", "reel_ideas"):
            if isinstance(prev.get(k), list):
                out.extend(str(v) for v in prev[k][:3])
        return out
    except Exception:
        return []


def collect_site_ideas() -> dict:
    site_url = "https://barmx.pages.dev"
    page_text = ""
    for fetch_url in (site_url, f"https://r.jina.ai/{site_url}"):
        try:
            raw = http_get(fetch_url, timeout=30)
            cleaned = strip_html(raw) if fetch_url == site_url else raw.strip()
            if len(cleaned) > 200:
                page_text = cleaned[:5500]
                break
        except Exception as e:
            print(f"[growth_collector] site fetch failed ({fetch_url}): {e}")

    prev_ideas = load_previous_ideas()
    avoid_block = ("\nAvoid repeating these previous suggestions:\n- " + "\n- ".join(prev_ideas)) if prev_ideas else ""
    prompt = (
        f"You are a B2B hospitality growth strategist reviewing {site_url} (JIGGER by BarMX).\n"
        f"Live site content:\n{page_text or 'Bar/cafe inventory, pour-cost control, $29 menu audit, $19/mo Pro.'}\n"
        f"{avoid_block}\n\n"
        "Return ONLY valid JSON with keys:\n"
        '{"conversion_ideas":["3 specific experiments to land the FIRST paying customer this week"],'
        '"reel_ideas":["3 punchy 25-30s Shorts/Reels hooks about pour-cost waste or pricing"],'
        '"offer_angle":"1 sharp sentence offering a free 2-drink margin check leading to the $29 24-Hour Menu Cost Audit",'
        '"next_code_task":"1 concrete small code/UX improvement we can ship today in index.html or app.html"}'
    )
    fallback = {
        "conversion_ideas": [
            "Pin a short screen-record demo beside the $29 24-Hour Menu Cost Audit button showing a real 2-drink margin fix.",
            "Add a WhatsApp/Telegram quick-reply button right under the Waste Loss Calculator.",
            "Show a sample before/after menu audit card (3 drinks, cost %, suggested price) above #pricing.",
        ],
        "reel_ideas": [
            "Your most popular latte might be losing you money on every cup — here's the 10-second check.",
            "One 15ml over-pour on 40 cocktails a night drains over $140 every single week.",
            "3 menu pricing traps that silently kill cafe profit even when the shop is packed.",
        ],
        "offer_angle": "Send me your public menu and I'll audit 2 drinks free in 10 minutes — upgrade to the full $29 24-Hour Menu Cost Audit only if it finds savings.",
        "next_code_task": "Add a compact sample 'Before vs After Menu Audit' proof card inside index.html above #pricing.",
    }
    data, ai_source = groq_json(prompt, fallback)
    data.update({"ai_source": ai_source, "updated_at": datetime.now(timezone.utc).isoformat(), "source_url": site_url})
    IDEAS_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[growth_collector] ideas saved via {ai_source}")
    return data


def _valid_lead_url(url: str) -> bool:
    return url.startswith("http") and not any(s in url.lower() for s in SKIP_DOMAINS)


def parse_ddg_results(page_html: str) -> list[dict]:
    hits = []
    for pat in (
        r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
        r"class='result-link'[^>]*href='([^']+)'[^>]*>(.*?)</a>",
        r'<a[^>]+href="([^"]*uddg=[^"]+)"[^>]*>(.*?)</a>',
    ):
        for m in re.finditer(pat, page_html, re.S | re.I):
            raw_href, raw_title = m.group(1), m.group(2)
            parsed = urllib.parse.parse_qs(urllib.parse.urlparse(html.unescape(raw_href)).query)
            url = parsed.get("uddg", [raw_href])[0]
            if not _valid_lead_url(url):
                continue
            title = strip_html(raw_title)[:100]
            if len(title) >= 3:
                hits.append({"name": title, "url": url.split("#")[0]})
        if hits:
            break
    return hits


def parse_bing_results(page_html: str) -> list[dict]:
    hits = []
    for m in re.finditer(r'<li[^>]+class="[^"]*b_algo[^"]*"[^>]*>.*?<h2[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', page_html, re.S | re.I):
        url, raw_title = html.unescape(m.group(1)), m.group(2)
        if not _valid_lead_url(url):
            continue
        title = strip_html(raw_title)[:100]
        if len(title) >= 3:
            hits.append({"name": title, "url": url.split("#")[0]})
    return hits


def search_nominatim(query: str) -> list[dict]:
    clean_q = re.sub(r"\b(menu|email|contact)\b", "", query, flags=re.I).strip()
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({
        "q": clean_q, "format": "jsonv2", "limit": 10, "extratags": 1
    })
    req = urllib.request.Request(url, headers={
        "User-Agent": "BarMX-GrowthCollector/1.0 (https://barmx.pages.dev)",
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=15) as r:
        items = json.loads(r.read().decode("utf-8"))
    hits = []
    for it in items:
        et = it.get("extratags") or {}
        web = (et.get("website") or et.get("contact:website") or "").strip()
        name = (it.get("name") or "").strip()
        if name and web and _valid_lead_url(web):
            hits.append({"name": name[:100], "url": web.split("#")[0]})
    return hits


def search_web_leads(query: str) -> list[dict]:
    try:
        hits = search_nominatim(query)
        print(f"[growth_collector] nominatim for '{query}' -> {len(hits)} hits")
        if hits:
            return hits
    except Exception as e:
        print(f"[growth_collector] nominatim failed for '{query}': {type(e).__name__}: {e}")
    q_enc = urllib.parse.quote(query)
    for label, url, parser in (
        ("ddg_html", f"https://html.duckduckgo.com/html/?q={q_enc}", parse_ddg_results),
        ("ddg_lite", f"https://lite.duckduckgo.com/lite/?q={q_enc}", parse_ddg_results),
        ("bing", f"https://www.bing.com/search?q={q_enc}&count=12", parse_bing_results),
    ):
        try:
            hits = parser(http_get(url, timeout=20))
            print(f"[growth_collector] {label} for '{query}' -> {len(hits)} hits")
            if hits:
                return hits
        except Exception as e:
            print(f"[growth_collector] {label} failed for '{query}': {type(e).__name__}: {e}")
    return []


def collect_leads() -> list[dict]:
    existing = []
    if LEADS_JSON.exists():
        try:
            existing = json.loads(LEADS_JSON.read_text(encoding="utf-8"))
        except Exception:
            existing = []
    seen = {item.get("url", "").rstrip("/").lower() for item in existing}
    aff_links = os.getenv("AFFILIATE_LINKS", "").strip()
    aff_line = (
        f"\n\nP.S. If missed phone orders or peak-hour reservations are also costing you covers, "
        f"check out RingFoods (AI phone agent for restaurants): {aff_links}"
        if aff_links else ""
    )
    now = datetime.now(timezone.utc).isoformat()
    added = []
    for q in SEARCH_QUERIES:
        if len(added) >= 12:
            break
        for hit in search_web_leads(q):
            key = hit["url"].rstrip("/").lower()
            if key in seen or not hit["name"]:
                continue
            seen.add(key)
            lead = {
                "found_at": now,
                "status": "new_draft",
                "name": hit["name"],
                "url": hit["url"],
                "query": q,
                "affiliate_links": aff_links,
                "outreach_draft": (
                    f"Hey {hit['name']} team — I run JIGGER by BarMX (cost control for cafes & bars). "
                    "Happy to run a free 2-drink margin & pour-waste breakdown from your public menu—no signup needed. "
                    f"If it uncovers savings, we also offer a $29 24-Hour Menu Cost Audit. Want me to send it over?{aff_line}"
                ),
            }
            existing.append(lead)
            added.append(lead)
            if len(added) >= 12:
                break
    existing = existing[-200:]
    LEADS_JSON.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    fields = ["found_at", "status", "name", "url", "query", "affiliate_links", "outreach_draft"]
    with LEADS_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for row in existing:
            w.writerow({k: row.get(k, "") for k in fields})
    return added


def notify(ideas: dict, added: list[dict]) -> None:
    tok, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not tok or not chat:
        return
    top_conv = (ideas.get("conversion_ideas") or ["—"])[0]
    top_reel = (ideas.get("reel_ideas") or ["—"])[0]
    next_code = ideas.get("next_code_task") or "—"
    src = ideas.get("ai_source", "unknown")
    msg = (
        f"📈 BarMX Growth Collector ({src}):\n"
        f"🎯 عملاء جدد (مسوّدات بدون إرسال): {len(added)}\n"
        f"💡 أفضل فكرة تحويل:\n{top_conv[:240]}\n"
        f"🎬 فكرة ريلز:\n{top_reel[:180]}\n"
        f"🛠 خطوة كود مقترحة:\n{next_code[:180]}\n"
        f"📁 public/browser_state/leads.csv & ideas.json"
    )
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{tok}/sendMessage",
        data=json.dumps({"chat_id": chat, "text": msg}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        urllib.request.urlopen(req, timeout=15)
    except Exception as e:
        print(f"[growth_collector] telegram notify failed: {e}")


if __name__ == "__main__":
    ideas = collect_site_ideas()
    added = collect_leads()
    notify(ideas, added)
    print(f"✅ Done: {len(added)} new leads, {len(ideas.get('conversion_ideas', []))} site ideas ({ideas.get('ai_source')}).")
