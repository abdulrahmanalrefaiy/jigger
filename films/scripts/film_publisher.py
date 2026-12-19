#!/usr/bin/env python3
"""Standalone Storage, Hub Manifest & Telegram Notifier for Cinema Long-Form Episodes."""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib import request, error


def upload_r2(file_path, object_key):
    ep, ak, sk, bk, pb = [os.getenv(k, "").strip() for k in ("R2_ENDPOINT_URL", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET", "R2_PUBLIC_BASE_URL")]
    if not all([ep, ak, sk, bk, pb]):
        return None
    import boto3
    s3 = boto3.client("s3", endpoint_url=ep, aws_access_key_id=ak, aws_secret_access_key=sk, region_name="auto")
    s3.upload_file(str(file_path), bk, object_key, ExtraArgs={"ContentType": "video/mp4"})
    return f"{pb.rstrip('/')}/{object_key}"


def upload_supabase(file_path, bucket, object_key, max_mb):
    size_mb = Path(file_path).stat().st_size / (1024 * 1024)
    if size_mb > max_mb:
        print(f"[publisher] Skipping Supabase fallback: {size_mb:.1f} MB > {max_mb} MB limit")
        return None
    sb_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    sb_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip() or os.getenv("SUPABASE_KEY", "").strip()
    if not (sb_url and sb_key):
        return None
    req = request.Request(
        f"{sb_url}/storage/v1/object/{bucket}/{object_key}", data=Path(file_path).read_bytes(), method="POST",
        headers={"Authorization": f"Bearer {sb_key}", "apikey": sb_key, "Content-Type": "video/mp4", "x-upsert": "true"},
    )
    try:
        with request.urlopen(req, timeout=300) as resp:
            if resp.status not in (200, 201):
                raise RuntimeError(f"Supabase upload HTTP {resp.status}")
    except error.HTTPError as e:
        raise RuntimeError(f"Supabase upload failed HTTP {e.code}")
    return f"{sb_url}/storage/v1/object/public/{bucket}/{object_key}"


def notify_telegram(record):
    url = os.getenv("TELEGRAM_NOTIFY_URL", "").strip()
    if not url:
        return
    msg = f"🎬 حلقة جديدة جاهزة (Cinema)\nالعنوان: {record['title']}\nالدقة: {record['resolution']} | المدة: {record['duration_sec']}s | الحجم: {record['size_mb']} MB\nالتخزين: {record['storage_provider']}\n{record['video_url'] or 'مرفوعة كـ GitHub Actions Artifact'}"
    try:
        request.urlopen(request.Request(url, data=json.dumps({"message": msg, "text": msg}).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST"), timeout=20)
        print("[publisher] Telegram notified")
    except Exception as exc:
        print(f"[publisher] Telegram skipped: {exc}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="films/configs/film_config.json")
    parser.add_argument("--meta", default="films/output/latest_film_meta.json")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    meta = json.loads(Path(args.meta).read_text(encoding="utf-8"))
    mp4 = Path(meta["local_path"])
    storage_cfg, max_mb = cfg["storage"], float(cfg.get("supabase_max_mb", 48))

    storage_provider, video_url = "artifact_only", ""
    r2_url = upload_r2(mp4, f"{storage_cfg['r2_prefix']}/{mp4.name}")
    if r2_url:
        storage_provider, video_url = "cloudflare_r2", r2_url
    else:
        sb_url = upload_supabase(mp4, storage_cfg["supabase_bucket"], f"{storage_cfg['supabase_prefix']}/{mp4.name}", max_mb)
        if sb_url:
            storage_provider, video_url = "supabase_storage", sb_url

    manifest_path = Path(storage_cfg["manifest_file"])
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    entries = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []
    record = {
        "id": meta["id"], "film_id": meta["film_id"], "title": meta["title"], "genre": meta["genre"],
        "language": meta["language"], "writer_provider": meta.get("writer_provider", "manual"),
        "resolution": meta["resolution"], "fps": meta["fps"], "duration_sec": meta["duration_sec"],
        "size_mb": meta["size_mb"], "storage_provider": storage_provider, "video_url": video_url,
        "published_at": datetime.now(timezone.utc).isoformat(),
    }
    entries = [e for e in entries if e.get("id") != record["id"]]
    entries.insert(0, record)
    manifest_path.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    notify_telegram(record)
    print(f"PUBLISHED_FILM: provider={storage_provider} url={video_url or 'NONE'}")


if __name__ == "__main__":
    main()
