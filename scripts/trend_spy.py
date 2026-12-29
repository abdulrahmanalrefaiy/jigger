import datetime, json, os, subprocess, urllib.request, urllib.parse

QUERIES = [
    "valorant cs2 edpi sensitivity shorts",
    "gaming aim reflex test challenge shorts",
    "hard gaming quiz trivia shorts",
    "satisfying browser mini game html5 shorts",
]

items = []
seen = set()

for q in QUERIES:
    cmd = [
        "yt-dlp",
        "--dump-json",
        "--flat-playlist",
        "--no-warnings",
        "--playlist-end", "5",
        f"ytsearch5:{q}",
    ]
    try:
        out = subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL, timeout=45)
    except Exception as e:
        print(f"WARN query failed ({q}): {e}")
        continue
    for line in out.splitlines():
        try:
            d = json.loads(line)
        except Exception:
            continue
        vid = d.get("id")
        if not vid or vid in seen:
            continue
        seen.add(vid)
        items.append({
            "query": q,
            "id": vid,
            "title": (d.get("title") or "")[:120],
            "url": f"https://www.youtube.com/watch?v={vid}",
            "channel": d.get("channel") or d.get("uploader") or "",
            "view_count": d.get("view_count"),
            "duration": d.get("duration"),
        })

items.sort(key=lambda x: x.get("view_count") or 0, reverse=True)
top = items[:12]

payload = {
    "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "channel_target": "@refaiygaming2027",
    "traffic_landing": "https://barmx.pages.dev/tideloop/",
    "ideas_count": len(top),
    "ideas": top,
}

os.makedirs("data", exist_ok=True)
with open("data/trend_ideas.json", "w", encoding="utf-8") as f:
    json.dump(payload, f, ensure_ascii=False, indent=2)

print(f"OK: saved {len(top)} ideas to data/trend_ideas.json")

token = os.environ.get("TELEGRAM_BOT_TOKEN")
chat_id = os.environ.get("TELEGRAM_CHAT_ID")
if token and chat_id and top:
    lines = ["🎮 رادار أفكار الشورتس اليومي (@refaiygaming2027):"]
    for i, it in enumerate(top[:5], 1):
        vc = f"{it['view_count']:,}" if isinstance(it.get("view_count"), int) else "n/a"
        lines.append(f"{i}. {it['title']} ({vc} views)\n{it['url']}")
    lines.append("\nوجّه الزوار إلى:\nhttps://barmx.pages.dev/tideloop/\nhttps://barmx.pages.dev/gaming-tools")
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": "\n".join(lines)}).encode()
    try:
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=data, timeout=15)
        print("OK: Telegram summary sent")
    except Exception as e:
        print(f"WARN Telegram failed: {e}")
