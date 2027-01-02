#!/usr/bin/env python3
"""Uploads recorded RideLoop 3D / Zunorik 3D gameplay MP4 to Refaiy Gaming YouTube Shorts."""
import argparse, datetime, json, os, urllib.parse, urllib.request
from pathlib import Path

GAMES = {
    "rideloop": {
        "name": "RideLoop 3D",
        "web": "https://barmx.pages.dev/tideloop/",
        "tg": "https://barmx.pages.dev/tideloop-tg/",
        "titles": [
            "Can you beat my RideLoop 3D run? #shorts",
            "1-hand neon rush in RideLoop 3D #shorts",
            "Try surviving 20s in RideLoop 3D #shorts",
        ],
        "tags": "#rideloop #webgame #shorts",
    },
    "zunorik": {
        "name": "Zunorik 3D",
        "web": "https://barmx.pages.dev/zunorik/",
        "tg": "https://barmx.pages.dev/zunorik-tg/",
        "titles": [
            "Fastest 3-lane run in Zunorik 3D #shorts",
            "Can you dodge faster in Zunorik 3D? #shorts",
            "Zunorik 3D neon run — your turn #shorts",
        ],
        "tags": "#zunorik #webgame #shorts",
    },
    "quiz": {
        "name": "Daily Gaming IQ Quiz",
        "web": "https://barmx.pages.dev/quiz",
        "tg": "https://barmx.pages.dev/tideloop-tg/",
        "titles": [
            "Only 1% of gamers know this! #shorts #gaming",
            "Quick Gaming IQ Test — beat 10/10! #shorts",
            "Can you solve this gamer question? #shorts",
        ],
        "tags": "#gamingquiz #gamer #shorts",
    },
}

def get_access_token() -> str:
    data = urllib.parse.urlencode({
        "client_id": os.environ["YOUTUBE_CLIENT_ID"],
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": os.environ["YOUTUBE_VIRAL_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())["access_token"]

def upload_short(game: str, mp4_path: Path):
    meta = GAMES.get(game.lower(), GAMES["rideloop"])
    if not mp4_path.exists():
        raise FileNotFoundError(f"Missing video: {mp4_path}")
    day_idx = datetime.datetime.utcnow().toordinal()
    title = meta["titles"][day_idx % len(meta["titles"])]
    desc = (f"Play full 10-question quiz free: {meta['web']}\n\n{meta['tags']}" if game.lower()=="quiz" else f"Play {meta['name']}: {meta['web']}\nTelegram: {meta['tg']}\n\n{meta['tags']}")
    token = get_access_token()
    video_bytes = mp4_path.read_bytes()
    init_body = json.dumps({
        "snippet": {
            "title": title[:95],
            "description": desc,
            "categoryId": "20",
            "defaultLanguage": "en",
        },
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
    }).encode("utf-8")
    init_req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=init_body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
            "X-Upload-Content-Length": str(len(video_bytes)),
        },
    )
    with urllib.request.urlopen(init_req, timeout=30) as r:
        upload_url = r.headers["Location"]
    up_req = urllib.request.Request(
        upload_url,
        data=video_bytes,
        method="PUT",
        headers={"Content-Type": "video/mp4", "Content-Length": str(len(video_bytes))},
    )
    with urllib.request.urlopen(up_req, timeout=180) as r:
        res = json.loads(r.read().decode())
    vid = res.get("id", "")
    try:
        from yt_comment_helper import post_first_comment
        _tok = locals().get('at') or locals().get('access_token') or locals().get('token') or ''
        post_first_comment(_tok, vid, 'zynx')
    except Exception as _ce:
        print('[yt_comment] err:', _ce)
    print(f"UPLOADED_SHORT: https://youtube.com/shorts/{vid} | game={game} | title={title}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", default="rideloop")
    args = ap.parse_args()
    g = args.game.lower() if args.game.lower() in GAMES else "rideloop"
    upload_short(g, Path(f"public/gameplay/{g}_short.mp4"))
