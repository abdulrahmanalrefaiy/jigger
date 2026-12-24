#!/usr/bin/env python3
"""Fetch YouTube 350-day stats: GitHub API key -> yt-dlp (no key) -> RSS (no key)."""
import datetime, json, os, subprocess, sys, urllib.parse, urllib.request, xml.etree.ElementTree as ET

CFG_PATH, OUT_PATH = "config/youtube_channels.json", "data/yt_stats.json"
UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
API_KEY = os.environ.get("YOUTUBE_API_KEY", "").strip()
DAYS_WINDOW = 350

def load_channels():
    if os.path.exists(CFG_PATH):
        return json.load(open(CFG_PATH, encoding="utf-8"))
    return [
        {"key": "athar", "name": "أثر (Athar)", "handle": "", "channel_id": os.environ.get("YT_CHANNEL_ATHAR", "").strip(), "cls": "athar"},
        {"key": "barmx", "name": "BarMX / JIGGER", "handle": "", "channel_id": os.environ.get("YT_CHANNEL_BARMX", "").strip(), "cls": "barmx"},
        {"key": "gaming", "name": "AI Gaming", "handle": "", "channel_id": os.environ.get("YT_CHANNEL_GAMING", "").strip(), "cls": "gaming"},
    ]

def fetch_via_api(ch):
    cid, handle = ch.get("channel_id", "").strip(), ch.get("handle", "").strip().lstrip("@")
    if not API_KEY or (not cid and not handle):
        return None
    q = f"id={urllib.parse.quote(cid)}" if cid else f"forHandle={urllib.parse.quote(handle)}"
    with urllib.request.urlopen(urllib.request.Request(f"https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics&{q}&key={urllib.parse.quote(API_KEY)}", headers={"User-Agent": UA}), timeout=20) as r:
        items = json.loads(r.read().decode("utf-8")).get("items") or []
    if not items:
        return None
    item = items[0]; cid = item["id"]
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=DAYS_WINDOW)).isoformat().replace("+00:00", "Z")
    vids, page_tok = [], ""
    for _ in range(4):
        s_url = f"https://www.googleapis.com/youtube/v3/search?part=id&channelId={cid}&publishedAfter={urllib.parse.quote(since)}&type=video&order=date&maxResults=50" + (f"&pageToken={page_tok}" if page_tok else "") + f"&key={urllib.parse.quote(API_KEY)}"
        with urllib.request.urlopen(urllib.request.Request(s_url, headers={"User-Agent": UA}), timeout=20) as r:
            sj = json.loads(r.read().decode("utf-8"))
        ids = [x.get("id", {}).get("videoId") for x in sj.get("items", []) if x.get("id", {}).get("videoId")]
        if ids:
            with urllib.request.urlopen(urllib.request.Request(f"https://www.googleapis.com/youtube/v3/videos?part=snippet,statistics&id={','.join(ids)}&key={urllib.parse.quote(API_KEY)}", headers={"User-Agent": UA}), timeout=20) as r:
                vj = json.loads(r.read().decode("utf-8"))
            for v in vj.get("items", []):
                vids.append({"id": v["id"], "title": v.get("snippet", {}).get("title", ""), "published_at": v.get("snippet", {}).get("publishedAt", ""), "views": int(v.get("statistics", {}).get("viewCount", 0)), "likes": int(v.get("statistics", {}).get("likeCount", 0))})
        page_tok = sj.get("nextPageToken", "")
        if not page_tok:
            break
    return {"source": "youtube_api", "channel_id": cid, "title": item.get("snippet", {}).get("title", ch["name"]), "subscribers": int(item.get("statistics", {}).get("subscriberCount", 0)), "total_views": int(item.get("statistics", {}).get("viewCount", 0)), "video_count_350d": len(vids), "views_350d": sum(v["views"] for v in vids), "videos": sorted(vids, key=lambda x: x["views"], reverse=True)[:10], "weak_videos": sorted(vids, key=lambda x: x["views"])[:5]}

def fetch_via_ytdlp(ch):
    target = ch.get("channel_url") or (f"https://www.youtube.com/@{ch['handle'].lstrip('@')}" if ch.get("handle") else "")
    if not target and ch.get("channel_id"):
        target = f"https://www.youtube.com/channel/{ch['channel_id']}"
    if not target:
        return None
    vids_map, meta = {}, {}
    for suffix in ("/videos", "/shorts"):
        try:
            res = subprocess.run(
                ["yt-dlp", "--dump-single-json", "--flat-playlist", "--playlist-end", "60", target + suffix],
                capture_output=True, text=True, timeout=60,
            )
            if res.returncode != 0 or not res.stdout.strip():
                continue
            d = json.loads(res.stdout)
            if not meta:
                meta = d
            elif not meta.get("channel_follower_count") and d.get("channel_follower_count"):
                meta["channel_follower_count"] = d.get("channel_follower_count")
            for e in (d.get("entries") or []):
                if not e or not e.get("id"):
                    continue
                vid = e["id"]
                vids_map[vid] = {
                    "id": vid,
                    "title": e.get("title", ""),
                    "published_at": e.get("upload_date", ""),
                    "views": int(e.get("view_count") or 0),
                    "likes": 0,
                }
        except Exception:
            continue
    if not vids_map and not meta:
        return None
    vids = list(vids_map.values())
    return {
        "source": "yt_dlp_no_key",
        "channel_id": meta.get("channel_id") or ch.get("channel_id", ""),
        "title": meta.get("channel") or meta.get("title") or ch["name"],
        "subscribers": int(meta.get("channel_follower_count") or 0),
        "total_views": sum(v["views"] for v in vids),
        "video_count_350d": len(vids),
        "views_350d": sum(v["views"] for v in vids),
        "videos": sorted(vids, key=lambda x: x["views"], reverse=True)[:10],
        "weak_videos": sorted(vids, key=lambda x: x["views"])[:5],
    }


def fetch_via_rss(ch):
    cid = ch.get("channel_id", "").strip()
    if not cid:
        return None
    try:
        xml_txt = urllib.request.urlopen(urllib.request.Request(f"https://www.youtube.com/feeds/videos.xml?channel_id={urllib.parse.quote(cid)}", headers={"User-Agent": UA}), timeout=15).read()
        root = ET.fromstring(xml_txt)
        ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "m": "http://search.yahoo.com/mrss/"}
        vids = [{"id": e.findtext("yt:videoId", "", ns), "title": e.findtext("a:title", "", ns), "published_at": e.findtext("a:published", "", ns), "views": int(e.find("m:group/m:community/m:statistics", ns).attrib.get("views", "0")) if e.find("m:group/m:community/m:statistics", ns) is not None else 0, "likes": 0} for e in root.findall("a:entry", ns)]
        return {"source": "youtube_rss_last15", "channel_id": cid, "title": root.findtext("a:title", ch["name"], ns), "subscribers": 0, "total_views": sum(v["views"] for v in vids), "video_count_350d": len(vids), "views_350d": sum(v["views"] for v in vids), "videos": sorted(vids, key=lambda x: x["views"], reverse=True)[:10], "weak_videos": sorted(vids, key=lambda x: x["views"])[:5]}
    except Exception:
        return None

def main():
    os.makedirs("data", exist_ok=True)
    out = []
    for ch in load_channels():
        data = None
        for fn in (fetch_via_api, fetch_via_ytdlp, fetch_via_rss):
            try:
                cand = fn(ch)
            except Exception as e:
                cand = None
                print(f"[warn] {ch['key']} {fn.__name__}: {e}", file=sys.stderr)
            if not cand:
                continue
            if data is None or (cand.get("total_views", 0) > data.get("total_views", 0)):
                data = cand
            if data.get("source") == "youtube_api" or (data.get("total_views", 0) > 0 and fn is fetch_via_rss):
                break
        if data and data.get("source") == "yt_dlp_no_key":
            rss = fetch_via_rss({**ch, "channel_id": data.get("channel_id") or ch.get("channel_id", "")})
            if rss:
                rmap = {v["id"]: v for v in rss.get("videos", [])}
                for v in data.get("videos", []):
                    if v.get("views", 0) == 0 and v["id"] in rmap:
                        v["views"] = rmap[v["id"]].get("views", 0)
                if rss.get("total_views", 0) > data.get("total_views", 0):
                    data["total_views"] = rss["total_views"]
                    data["views_350d"] = rss["views_350d"]
                    data["videos"] = rss["videos"]
                    data["source"] = "yt_dlp+rss_merged" 
        if not data:
            data = {"source": "unconfigured", "channel_id": ch.get("channel_id", ""), "title": ch["name"], "subscribers": 0, "total_views": 0, "video_count_350d": 0, "views_350d": 0, "videos": [], "weak_videos": []}
        data.update({"key": ch["key"], "label": ch["name"], "handle": ch.get("handle", ""), "cls": ch.get("cls", "other")})
        out.append(data)
    json.dump({"updated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "window_days": DAYS_WINDOW, "channels": out}, open(OUT_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("WROTE", OUT_PATH)

if __name__ == "__main__":
    main()
