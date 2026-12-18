#!/usr/bin/env python3
"""Auto-upload ONLY approved videos from data/ready_videos.json to YouTube."""
import datetime, json, os, subprocess, sys, urllib.parse, urllib.request

UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
HUB_JSON = "data/ready_videos.json"
TOKEN_ENV = {
    "athar": "YOUTUBE_ATHAR_REFRESH_TOKEN",
    "barmx": "YOUTUBE_REFRESH_TOKEN",
    "gaming": "YOUTUBE_VIRAL_REFRESH_TOKEN",
}
TG_DEFAULT = "https://gwhwevsjfrqewvoeaquz.supabase.co/functions/v1/notify-telegram"

def get_access_token(channel):
    cid, sec, rtok = os.environ.get("YOUTUBE_CLIENT_ID", ""), os.environ.get("YOUTUBE_CLIENT_SECRET", ""), os.environ.get(TOKEN_ENV.get(channel, ""), "")
    if not cid or not sec or not rtok:
        raise RuntimeError(f"Missing YouTube OAuth secrets for channel={channel}")
    data = urllib.parse.urlencode({"client_id": cid, "client_secret": sec, "refresh_token": rtok, "grant_type": "refresh_token"}).encode("utf-8")
    with urllib.request.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data=data, method="POST"), timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))["access_token"]

def verify_not_black(mp4_path):
    chk = mp4_path + ".yt_qa.png"
    subprocess.run(["ffmpeg", "-y", "-ss", "2", "-i", mp4_path, "-frames:v", "1", chk], capture_output=True)
    if os.path.exists(chk):
        from PIL import Image, ImageStat
        st = ImageStat.Stat(Image.open(chk).convert("RGB"))
        os.remove(chk)
        if sum(st.mean) / 3.0 < 16.0 or max(st.stddev) < 10.0:
            raise RuntimeError("ABORT YOUTUBE UPLOAD: black/blank frame detected")

def upload_video(mp4_path, title, description, access_token):
    meta = json.dumps({
        "snippet": {"title": title[:95], "description": description[:4500], "categoryId": "22"},
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
    }).encode("utf-8")
    init_req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=meta,
        headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(os.path.getsize(mp4_path))},
        method="POST",
    )
    with urllib.request.urlopen(init_req, timeout=30) as r:
        upload_url = r.headers["Location"]
    with urllib.request.urlopen(urllib.request.Request(upload_url, data=open(mp4_path, "rb").read(), headers={"Authorization": f"Bearer {access_token}", "Content-Type": "video/mp4"}, method="PUT"), timeout=240) as r:
        return f"https://youtube.com/watch?v={json.loads(r.read().decode('utf-8'))['id']}"

def notify_tg(msg):
    try:
        urllib.request.urlopen(urllib.request.Request(os.environ.get("TELEGRAM_WEBHOOK_URL", TG_DEFAULT), data=json.dumps({"message": msg, "text": msg}).encode("utf-8"), headers={"Content-Type": "application/json", "User-Agent": UA}, method="POST"), timeout=15).read()
    except Exception:
        pass

def main():
    if not os.path.exists(HUB_JSON):
        print("No data/ready_videos.json found."); return
    data = json.load(open(HUB_JSON, encoding="utf-8"))
    uploaded = 0
    for v in data.get("videos", []):
        if v.get("status") != "approved" or v.get("youtube_url") or not v.get("mp4_url"):
            continue
        ch = v.get("channel", "")
        if ch not in TOKEN_ENV:
            continue
        local_mp4 = f"/tmp/approved_{v['id']}.mp4"
        try:
            urllib.request.urlretrieve(v["mp4_url"], local_mp4)
            verify_not_black(local_mp4)
            yt_url = upload_video(local_mp4, v.get("title", "BarMX Video"), v.get("description", v.get("title", "")), get_access_token(ch))
            v.update({"status": "published", "youtube_url": yt_url, "published_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")})
            uploaded += 1
            print(f"PUBLISHED [{ch}]: {yt_url}")
            notify_tg(f"🚀 تم النشر التلقائي على يوتيوب ({ch})\n{v.get('title','')}\n{yt_url}")
        except Exception as e:
            print(f"[error] {v.get('id')}: {e}", file=sys.stderr)
            v["last_error"] = str(e)[:180]
        finally:
            if os.path.exists(local_mp4):
                os.remove(local_mp4)
    if uploaded:
        json.dump(data, open(HUB_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"DONE: uploaded={uploaded}")

if __name__ == "__main__":
    main()
