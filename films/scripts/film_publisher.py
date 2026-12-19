#!/usr/bin/env python3
"""Standalone Storage & Hub Publisher Connector for Films/Documentaries."""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib import request, error


def upload_r2(file_path, object_key):
    endpoint = os.getenv("R2_ENDPOINT_URL", "").strip()
    access_key = os.getenv("R2_ACCESS_KEY_ID", "").strip()
    secret_key = os.getenv("R2_SECRET_ACCESS_KEY", "").strip()
    bucket = os.getenv("R2_BUCKET", "").strip()
    public_base = os.getenv("R2_PUBLIC_BASE_URL", "").strip().rstrip("/")
    if not all([endpoint, access_key, secret_key, bucket, public_base]):
        return None
    import boto3
    s3 = boto3.client("s3", endpoint_url=endpoint, aws_access_key_id=access_key, aws_secret_access_key=secret_key, region_name="auto")
    s3.upload_file(str(file_path), bucket, object_key, ExtraArgs={"ContentType": "video/mp4"})
    return f"{public_base}/{object_key}"


def upload_supabase(file_path, bucket, object_key):
    sb_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    sb_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip() or os.getenv("SUPABASE_KEY", "").strip()
    if not (sb_url and sb_key):
        return None
    upload_url = f"{sb_url}/storage/v1/object/{bucket}/{object_key}"
    req = request.Request(
        upload_url, data=Path(file_path).read_bytes(), method="POST",
        headers={"Authorization": f"Bearer {sb_key}", "apikey": sb_key, "Content-Type": "video/mp4", "x-upsert": "true"},
    )
    try:
        with request.urlopen(req, timeout=300) as resp:
            if resp.status not in (200, 201):
                raise RuntimeError(f"Supabase upload HTTP {resp.status}")
    except error.HTTPError as e:
        raise RuntimeError(f"Supabase upload failed HTTP {e.code}: {e.read().decode('utf-8', 'ignore')[:300]}")
    return f"{sb_url}/storage/v1/object/public/{bucket}/{object_key}"


def main():
    parser = argparse.ArgumentParser(description="Publish generated film to dedicated storage & ready_films.json")
    parser.add_argument("--config", default="films/configs/film_config.json")
    parser.add_argument("--meta", default="films/output/latest_film_meta.json")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    meta = json.loads(Path(args.meta).read_text(encoding="utf-8"))
    mp4 = Path(meta["local_path"])
    if not mp4.exists():
        raise FileNotFoundError(f"Film file missing: {mp4}")

    storage_cfg = cfg["storage"]
    r2_key = f"{storage_cfg['r2_prefix']}/{mp4.name}"
    sb_key = f"{storage_cfg['supabase_prefix']}/{mp4.name}"

    storage_provider = "local_only"
    video_url = ""
    r2_url = upload_r2(mp4, r2_key)
    if r2_url:
        storage_provider, video_url = "cloudflare_r2", r2_url
    else:
        sb_url = upload_supabase(mp4, storage_cfg["supabase_bucket"], sb_key)
        if sb_url:
            storage_provider, video_url = "supabase_storage", sb_url

    manifest_path = Path(storage_cfg["manifest_file"])
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    entries = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []

    record = {
        "id": meta["id"],
        "film_id": meta["film_id"],
        "title": meta["title"],
        "genre": meta["genre"],
        "language": meta["language"],
        "resolution": meta["resolution"],
        "fps": meta["fps"],
        "duration_sec": meta["duration_sec"],
        "size_mb": meta["size_mb"],
        "storage_provider": storage_provider,
        "video_url": video_url,
        "published_at": datetime.now(timezone.utc).isoformat(),
    }
    entries = [e for e in entries if e.get("id") != record["id"]]
    entries.insert(0, record)
    manifest_path.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"PUBLISHED_FILM: provider={storage_provider} url={video_url or 'NONE'} manifest={manifest_path}")


if __name__ == "__main__":
    main()
