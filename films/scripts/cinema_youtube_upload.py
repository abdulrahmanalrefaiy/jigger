#!/usr/bin/env python3
"""Resumable YouTube uploader for Athar channel with 7:00 PM Beirut (17:00 UTC) scheduling."""
import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib import parse, request, error


def get_access_token(client_id, client_secret, refresh_token):
    data = parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }).encode("utf-8")
    req = request.Request("https://oauth2.googleapis.com/token", data=data, method="POST")
    with request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))["access_token"]


def next_publish_at_utc(hour_utc=17, minute_utc=0):
    now = datetime.now(timezone.utc)
    target = now.replace(hour=hour_utc, minute=minute_utc, second=0, microsecond=0)
    if target <= now + timedelta(minutes=15):
        target += timedelta(days=1)
    return target.strftime("%Y-%m-%dT%H:%M:%SZ")


def upload_video(mp4_path: Path, access_token: str, title: str, description: str, publish_at: str, category_id: str = "27", default_lang: str = "ar"):
    file_size = mp4_path.stat().st_size
    metadata = {
        "snippet": {
            "title": title[:95],
            "description": description[:4800],
            "categoryId": category_id,
            "defaultLanguage": default_lang,
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": publish_at,
            "selfDeclaredMadeForKids": False,
        },
    }
    init_req = request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=json.dumps(metadata, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(file_size),
            "X-Upload-Content-Type": "video/mp4",
        },
        method="POST",
    )
    with request.urlopen(init_req, timeout=60) as resp:
        upload_url = resp.headers["Location"]

    with mp4_path.open("rb") as f:
        put_req = request.Request(
            upload_url,
            data=f.read(),
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Length": str(file_size),
                "Content-Type": "video/mp4",
            },
            method="PUT",
        )
        with request.urlopen(put_req, timeout=600) as resp:
            return json.loads(resp.read().decode("utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--video", required=True)
    ap.add_argument("--hour-utc", type=int, default=17)
    ap.add_argument("--channel", choices=["athar", "barmx", "gaming"], default="athar")
    args = ap.parse_args()

    ch_cfg = {
        "athar": ("YOUTUBE_ATHAR_REFRESH_TOKEN", "27", "ar", "أثر"),
        "barmx": ("YOUTUBE_REFRESH_TOKEN", "28", "en", "BarMX"),
        "gaming": ("YOUTUBE_VIRAL_REFRESH_TOKEN", "20", "en", "Refaiy Gaming"),
    }
    tok_env, cat_id, lang, ch_label = ch_cfg[args.channel]
    cid = os.getenv("YOUTUBE_CLIENT_ID", "").strip()
    csec = os.getenv("YOUTUBE_CLIENT_SECRET", "").strip()
    rtok = os.getenv(tok_env, "").strip()
    if not (cid and csec and rtok):
        print(f"[yt] Missing YouTube secrets for {args.channel} ({tok_env}) - skipping upload.")
        sys.exit(1)

    ep = json.loads(Path(args.episode).read_text(encoding="utf-8"))
    title = ep.get("title", f"New Episode | {ch_label}")
    if args.channel == "athar" and "أثر" not in title:
        title = f"{title} | أثر"
    desc = ep.get("description") or f"{title}\n\nFull HD 1080p episode from {ch_label}."
    publish_at = next_publish_at_utc(args.hour_utc, 0)

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    from qa_gate import enforce_qa_gate
    enforce_qa_gate(args.video, title, f"cinema_{args.channel}", min_dur=60.0, min_w=1280, min_h=720)

    print(f"[yt] Uploading {args.video} to {args.channel}, scheduled for {publish_at}")
    token = get_access_token(cid, csec, rtok)
    res = upload_video(Path(args.video), token, title, desc, publish_at, category_id=cat_id, default_lang=lang)
    vid = res.get("id")
    print(f"[yt] Uploaded OK! https://youtu.be/{vid} (publishAt={publish_at})")


if __name__ == "__main__":
    main()
