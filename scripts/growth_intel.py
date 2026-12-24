#!/usr/bin/env python3
"""Zero-cost Growth Intel: combines real top-performing YouTube videos + fresh Google Trends queue."""
import json
from pathlib import Path

YT_STATS = Path("data/yt_stats.json")
CONTENT_QUEUE = Path("data/content_queue.json")

CHANNEL_IDS = {
    "athar": "UCvZvZ1DbkS7L9rF2RiFEc4A",
    "barmx": "UCnRFomCfGaUZC37W98h6ouw",
    "gaming": "",
}

def get_top_winners(channel: str, limit: int = 5) -> list:
    if not YT_STATS.exists():
        return []
    try:
        data = json.loads(YT_STATS.read_text(encoding="utf-8"))
        cid = CHANNEL_IDS.get(channel, "")
        for ch in data.get("channels", []):
            title = (ch.get("title") or "").lower()
            match = (
                (cid and ch.get("channel_id") == cid)
                or (channel == "athar" and "أثر" in title)
                or (channel == "barmx" and ("barmx" in title or "jigger" in title))
                or (channel == "gaming" and ("gaming" in title or "refaiy" in title))
            )
            if match:
                vids = [v for v in ch.get("videos", []) if v.get("title")]
                vids.sort(key=lambda x: int(x.get("views", 0) or 0), reverse=True)
                return [(v["title"], int(v.get("views", 0) or 0)) for v in vids[:limit]]
    except Exception as e:
        print(f"[growth_intel] yt_stats read skipped: {e}")
    return []

def get_fresh_trends(channel: str, limit: int = 3) -> list:
    if not CONTENT_QUEUE.exists():
        return []
    out = []
    try:
        q = json.loads(CONTENT_QUEUE.read_text(encoding="utf-8"))
        items = q.get(channel, []) if isinstance(q, dict) else q
        for it in items:
            if isinstance(it, dict):
                t = it.get("title") or it.get("topic") or ""
                if it.get("status") not in ("published", "done") and t:
                    out.append(t.strip())
            elif isinstance(it, str) and it.strip():
                out.append(it.strip())
            if len(out) >= limit:
                break
    except Exception as e:
        print(f"[growth_intel] queue read skipped: {e}")
    return out

def build_growth_context(channel: str) -> str:
    """Returns a concise prompt block with real winning patterns, series continuation, and fresh trends."""
    winners = get_top_winners(channel, limit=4)
    trends = get_fresh_trends(channel, limit=3)
    parts = []
    if winners:
        top_title, top_views = winners[0]
        w_txt = "; ".join(f"{t} ({v} views)" for t, v in winners)
        parts.append(
            f"REAL TOP PERFORMERS on this channel: {w_txt}. "
            f"Double down on the emotional depth, pacing, hook style, and theme of the #1 winner ('{top_title}', {top_views} views) "
            f"— if natural, frame this video as a fresh follow-up angle or next episode in that winning style/series (without repeating the script)."
        )
    if trends:
        parts.append("FRESH LIVE TRENDS to inspire a timely, accurate angle (never copy verbatim): " + " | ".join(trends))
    return "\n".join(parts)

def safe_growth_prompt(channel: str) -> str:
    try:
        ctx = build_growth_context(channel)
        return f"\n{ctx}\n" if ctx else ""
    except Exception:
        return ""

if __name__ == "__main__":
    for ch in ("athar", "barmx", "gaming"):
        print(f"=== {ch} ===")
        print(build_growth_context(ch) or "(no local data yet)")
