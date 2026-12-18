#!/usr/bin/env python3
"""Zero-key Trend Planner + Niche/Language Filter + SHA-256 Deduplication Queue."""
import datetime, hashlib, json, os, re, urllib.request, xml.etree.ElementTree as ET

UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
QUEUE_PATH, LEDGER_PATH = "data/content_queue.json", "data/published_ledger.json"

FEEDS = {
    "athar": ["https://trends.google.com/trending/rss?geo=SA", "https://trends.google.com/trending/rss?geo=EG"],
    "barmx": ["https://trends.google.com/trending/rss?geo=US", "https://trends.google.com/trending/rss?geo=GB"],
    "gaming": ["https://trends.google.com/trending/rss?geo=US"],
}
KEYWORDS = {
    "athar": ["قصة", "قصص", "تاريخ", "فلسفة", "حكمة", "أسطورة", "رواية", "حكاية", "كتاب", "أدب", "ليل", "صبر", "حضارة", "ميثولوجيا", "تأمل", "نوم", "سفر", "سر"],
    "barmx": ["bar", "coffee", "cafe", "cocktail", "restaurant", "menu", "business", "price", "cost", "ai", "profit", "tip", "drink", "hotel", "food"],
    "gaming": ["game", "gaming", "ps5", "xbox", "steam", "pc", "ai", "gta", "minecraft", "fortnite", "nvidia", "switch", "trailer", "mod", "npc"],
}
EVERGREEN_FALLBACK = {
    "athar": [
        "قصة ليلية عن صبر غريب في محطة قطار مهجورة",
        "سر الرجل الذي كان يترك رسالة واحدة كل فجر",
        "كيف غيّر قرار صغير في منتصف الليل مصير عائلة كاملة",
        "ثلاث دقائق صمت قبل أن ينفتح الباب القديم",
        "الحكمة المخفية في انتظار القطار الأخير تحت المطر",
    ],
    "barmx": [
        "Why a 15ml free-pour drift quietly drains $142 every Friday night",
        "The 60-second pre-shift par check that stops 86s during peak rush",
        "How specialty cafes cut milk and syrup waste by 18% with fixed recipes",
        "3 numbers every bar manager checks before locking up at 2 AM",
    ],
    "gaming": [
        "How AI NPCs are replacing scripted dialogue forever",
        "Why photorealistic indie games are beating AAA studios in 2026",
        "The hidden frame-gen trick doubling FPS on mid-range GPUs",
        "Why one tiny physics bug made this game go viral overnight",
    ],
}
SLOTS = {"athar": 4, "barmx": 2, "gaming": 4}
LABELS = {"athar": "أثر (Athar)", "barmx": "BarMX / JIGGER", "gaming": "AI Gaming"}

def norm_hash(text):
    clean = re.sub(r"[^\w\s\u0600-\u06FF]", "", (text or "").lower())
    return hashlib.sha256(re.sub(r"\s+", " ", clean).strip().encode("utf-8")).hexdigest()[:16]

def load_json(p, d):
    try:
        return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else d
    except Exception:
        return d

def is_on_niche(ch, title):
    if ch == "athar":
        # Require Arabic script and reject football/sports score clutter
        if not re.search(r"[\u0600-\u06FF]{4,}", title):
            return False
        if any(w in title for w in ["ضد", "مباراة", "دوري", "هدف", "طقس"]):
            return False
        return any(k in title for k in KEYWORDS[ch])
    tl = title.lower()
    if not re.search(r"[a-z]{3,}", tl) or " vs " in tl:
        return False
    return any(k in tl for k in KEYWORDS[ch])

def fetch_trends(url):
    try:
        raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=12).read()
        root = ET.fromstring(raw)
        return [(it.findtext("title") or "").strip() for it in root.findall("./channel/item") if (it.findtext("title") or "").strip()]
    except Exception:
        return []

def main():
    os.makedirs("data", exist_ok=True)
    queue = load_json(QUEUE_PATH, {"updated_at": "", "items": []})
    seen = set(load_json(LEDGER_PATH, [])) | {i.get("hash") for i in queue.get("items", []) if i.get("hash")}
    now = datetime.datetime.now(datetime.timezone.utc)
    today = now.strftime("%Y-%m-%d")
    new_items = []

    for ch, urls in FEEDS.items():
        candidates = []
        for u in urls:
            for t in fetch_trends(u):
                if is_on_niche(ch, t) and t not in candidates:
                    candidates.append(t)
        # Fill remaining slots from curated evergreen topics so nothing is off-topic
        for fb in EVERGREEN_FALLBACK[ch]:
            if fb not in candidates:
                candidates.append(fb)
        added = 0
        for t in candidates:
            if added >= SLOTS[ch]:
                break
            h = norm_hash(f"{ch}:{t}")
            if h in seen:
                continue
            seen.add(h)
            src = "google_trends" if t not in EVERGREEN_FALLBACK[ch] else "curated_niche"
            new_items.append({
                "id": f"{ch}_{today}_{added+1}_{h[:6]}",
                "hash": h, "channel": ch, "channel_label": LABELS[ch],
                "source": src, "title": t[:85],
                "schedule_utc": f"{today} {(8 + added * 3) % 24:02d}:00",
                "status": "planned",
            })
            added += 1

    all_items = (new_items + queue.get("items", []))[:100]
    json.dump({"updated_at": now.strftime("%Y-%m-%d %H:%M UTC"), "blocked_duplicates_total": len(seen), "new_today": len(new_items), "items": all_items}, open(QUEUE_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(sorted(seen), open(LEDGER_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"QUEUE OK: +{len(new_items)} new | total={len(all_items)} | dedup_ledger={len(seen)}")

if __name__ == "__main__":
    main()
