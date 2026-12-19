#!/usr/bin/env python3
"""Direct MP4 Publisher: QA -> Supabase Storage -> Telegram sendVideo -> data/ready_videos.json."""
import argparse, datetime, json, os, subprocess, sys, urllib.request

UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
HUB_JSON = "data/ready_videos.json"
BUCKET = os.environ.get("SUPABASE_VIDEO_BUCKET", "videos")

def check_video_qa(mp4_path):
    if not os.path.exists(mp4_path):
        raise RuntimeError(f"MP4 not found: {mp4_path}")
    size_mb = os.path.getsize(mp4_path) / (1024 * 1024)
    if size_mb < 0.8:
        raise RuntimeError(f"MP4 too small ({size_mb:.2f} MB) — aborting publish")
    chk_png = mp4_path + ".hub_qa.png"
    subprocess.run(["ffmpeg", "-y", "-ss", "2", "-i", mp4_path, "-frames:v", "1", chk_png], capture_output=True)
    mean_v, std_v = 0.0, 0.0
    if os.path.exists(chk_png):
        from PIL import Image, ImageStat
        st = ImageStat.Stat(Image.open(chk_png).convert("RGB"))
        mean_v, std_v = sum(st.mean) / 3.0, max(st.stddev)
        os.remove(chk_png)
        if mean_v < 16.0 or std_v < 10.0:
            raise RuntimeError(f"BLACK FRAME DETECTED (mean={mean_v:.1f}, std={std_v:.1f}) — aborting publish")
    return {"size_mb": round(size_mb, 2), "frame_mean": round(mean_v, 1), "frame_std": round(std_v, 1)}

def upload_cloudflare_r2(mp4_path, object_name):
    acct = os.environ.get("R2_ACCOUNT_ID", "").strip()
    ak = os.environ.get("R2_ACCESS_KEY_ID", "").strip()
    sk = os.environ.get("R2_SECRET_ACCESS_KEY", "").strip()
    bucket = os.environ.get("R2_BUCKET", "").strip()
    pub_base = os.environ.get("R2_PUBLIC_URL", "").strip().rstrip("/")
    if not (acct and ak and sk and bucket and pub_base):
        return ""
    try:
        import boto3
        from botocore.config import Config
        s3 = boto3.client(
            "s3",
            endpoint_url=f"https://{acct}.r2.cloudflarestorage.com",
            aws_access_key_id=ak,
            aws_secret_access_key=sk,
            region_name="auto",
            config=Config(signature_version="s3v4"),
        )
        s3.upload_file(
            mp4_path,
            bucket,
            object_name,
            ExtraArgs={"ContentType": "video/mp4", "CacheControl": "public, max-age=31536000"},
        )
        return f"{pub_base}/{object_name}"
    except Exception as e:
        print(f"[warn] Cloudflare R2 upload failed: {e}", file=sys.stderr)
        return ""

def upload_supabase_storage(mp4_path, object_name):
    sb_url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    sb_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not sb_url or not sb_key:
        return ""
    try:
        urllib.request.urlopen(urllib.request.Request(
            f"{sb_url}/storage/v1/bucket",
            data=json.dumps({"id": BUCKET, "name": BUCKET, "public": True}).encode("utf-8"),
            headers={"Authorization": f"Bearer {sb_key}", "apikey": sb_key, "Content-Type": "application/json", "User-Agent": UA},
            method="POST",
        ), timeout=15).read()
    except Exception:
        pass
    req = urllib.request.Request(
        f"{sb_url}/storage/v1/object/{BUCKET}/{object_name}",
        data=open(mp4_path, "rb").read(),
        headers={"Authorization": f"Bearer {sb_key}", "apikey": sb_key, "Content-Type": "video/mp4", "x-upsert": "true", "User-Agent": UA},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            if 200 <= r.status < 300:
                return f"{sb_url}/storage/v1/object/public/{BUCKET}/{object_name}"
    except Exception as e:
        print(f"[warn] Supabase Storage upload failed: {e}", file=sys.stderr)
    return ""

def send_telegram_video(mp4_path, caption):
    tok, cid = os.environ.get("TELEGRAM_BOT_TOKEN", ""), os.environ.get("TELEGRAM_CHAT_ID", "")
    if not tok or not cid or os.path.getsize(mp4_path) / (1024 * 1024) >= 45.0:
        return False
    r = subprocess.run([
        "curl", "-sS", "-m", "120", "-F", f"chat_id={cid}", "-F", f"caption={caption[:900]}",
        "-F", f"video=@{mp4_path};type=video/mp4", f"https://api.telegram.org/bot{tok}/sendVideo",
    ], capture_output=True, text=True)
    return r.returncode == 0 and '"ok":true' in r.stdout

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mp4", required=True)
    ap.add_argument("--channel", required=True, choices=["athar", "barmx", "gaming"])
    ap.add_argument("--title", required=True)
    args = ap.parse_args()
    qa = check_video_qa(args.mp4)
    now = datetime.datetime.now(datetime.timezone.utc)
    stamp = now.strftime("%Y%m%d_%H%M%S")
    mp4_url = upload_cloudflare_r2(args.mp4, f"{args.channel}/{stamp}.mp4") or upload_supabase_storage(args.mp4, f"{args.channel}/{stamp}.mp4")
    tg_ok = send_telegram_video(args.mp4, f"🎬 جاهز للنشر ({args.channel})\n{args.title}\nالحجم: {qa['size_mb']} MB")
    os.makedirs("data", exist_ok=True)
    data = json.load(open(HUB_JSON, encoding="utf-8")) if os.path.exists(HUB_JSON) else {"updated_at": "", "videos": []}
    entry = {"id": f"{args.channel}_{stamp}", "channel": args.channel, "title": args.title[:120], "mp4_url": mp4_url, "telegram_sent": tg_ok, "qa": qa, "created_at": now.strftime("%Y-%m-%d %H:%M UTC")}
    data["updated_at"] = entry["created_at"]
    data["videos"] = ([entry] + [v for v in data.get("videos", []) if v.get("id") != entry["id"]])[:40]
    json.dump(data, open(HUB_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"HUB OK | url={mp4_url or 'pending_secrets'} | tg={tg_ok} | qa={qa}")

if __name__ == "__main__":
    main()
