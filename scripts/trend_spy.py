import datetime, hashlib, json, os, re, subprocess, urllib.parse, urllib.request

LEDGER_PATH = "data/published_ledger.json"
OUT_PATH = "data/trend_ideas.json"

CHANNELS = {
    "gaming": {
        "label": "ZYNX Gaming (@refaiygaming2027)",
        "landing": "https://barmx.pages.dev/games/",
        "queries": [
            "satisfying browser mini game html5 shorts",
            "gaming aim reflex test challenge shorts",
            "hard gaming quiz trivia shorts",
        ],
    },
    "barmx": {
        "label": "BarMX × JIGGER (Hospitality)",
        "landing": "https://barmx.com",
        "queries": [
            "bar inventory pour cost tips shorts",
            "restaurant profit margin waste control",
            "cocktail costing bar manager tutorial",
        ],
    },
    "athar": {
        "label": "أثر (Athar — Books & Novels)",
        "landing": "https://barmx.pages.dev/athar/",
        "queries": [
            "ملخص كتاب رواية قصيرة شورتس",
            "قصة قبل النوم حكمة هادئة",
            "مراجعة روايات عربية صوتية",
        ],
    },
}

def norm_hash(text):
    clean = re.sub(r"[^\w\s\u0600-\u06FF]", "", (text or "").lower())
    return hashlib.sha256(re.sub(r"\s+", " ", clean).strip().encode("utf-8")).hexdigest()[:16]

def load_seen_hashes():
    seen = set()
    if os.path.exists(LEDGER_PATH):
        try:
            data = json.load(open(LEDGER_PATH, encoding="utf-8"))
            if isinstance(data, list):
                for row in data:
                    h = row.get("hash") or norm_hash(row.get("title", "")) if isinstance(row, dict) else norm_hash(str(row))
                    seen.add(h)
            elif isinstance(data, dict):
                for v in data.values():
                    if isinstance(v, list):
                        for row in v:
                            seen.add(row.get("hash") or norm_hash(row.get("title", "")) if isinstance(row, dict) else norm_hash(str(row)))
        except Exception:
            pass
    return seen

seen_hashes = load_seen_hashes()
seen_ids = set()
grouped = {}
total = 0

for ch, cfg in CHANNELS.items():
    items = []
    for q in cfg["queries"]:
        cmd = ["yt-dlp", "--dump-json", "--flat-playlist", "--no-warnings", "--playlist-end", "4", f"ytsearch4:{q}"]
        try:
            out = subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL, timeout=45)
        except Exception as e:
            print(f"WARN [{ch}] query failed ({q}): {e}")
            continue
        for line in out.splitlines():
            try:
                d = json.loads(line)
            except Exception:
                continue
            vid = d.get("id")
            title = (d.get("title") or "").strip()[:120]
            h = norm_hash(title)
            if not vid or not title or vid in seen_ids or h in seen_hashes:
                continue
            seen_ids.add(vid); seen_hashes.add(h)
            items.append({
                "hash": h, "query": q, "id": vid, "title": title,
                "url": f"https://www.youtube.com/watch?v={vid}",
                "channel": d.get("channel") or d.get("uploader") or "",
                "view_count": d.get("view_count"),
            })
    items.sort(key=lambda x: x.get("view_count") or 0, reverse=True)
    grouped[ch] = {"label": cfg["label"], "landing": cfg["landing"], "ideas": items[:8]}
    total += len(grouped[ch]["ideas"])

payload = {
    "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "dedup_ledger": LEDGER_PATH,
    "total_unique_ideas": total,
    "channels": grouped,
}
os.makedirs("data", exist_ok=True)
with open(OUT_PATH, "w", encoding="utf-8") as f:
    json.dump(payload, f, ensure_ascii=False, indent=2)
print(f"OK: saved {total} unique ideas across 3 channels to {OUT_PATH}")

token, chat_id = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
if token and chat_id and total:
    lines = ["📡 رادار التريند الموحّد (بدون تكرار):"]
    for ch, g in grouped.items():
        lines.append(f"\n• {g['label']} → {g['landing']}")
        for it in g["ideas"][:3]:
            vc = f"{it['view_count']:,}" if isinstance(it.get("view_count"), int) else "n/a"
            lines.append(f"  - {it['title']} ({vc})")
    try:
        data = urllib.parse.urlencode({"chat_id": chat_id, "text": "\n".join(lines)}).encode()
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=data, timeout=15)
        print("OK: Telegram summary sent")
    except Exception as e:
        print(f"WARN Telegram failed: {e}")
