#!/usr/bin/env python3
"""Reusable HD asset pool with Pixabay HD & Pexels fallback for Athar, Refaiy Gaming, and BarMX."""
import os, json, random, hashlib, urllib.request, urllib.parse
from pathlib import Path
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent / "assets" / "library"

CHANNEL_QUERIES = {
    "athar": ["ancient desert night stars", "historic architecture sunset", "lantern night old city"],
    "gaming": ["neon cyberpunk city night", "gaming setup rgb dark", "futuristic neon street"],
    "barmx": ["cocktail bar bartender pour", "espresso coffee latte art dark", "bar bottles moody"],
}

def save_to_library(channel: str, image_path: Path):
    """Archive a successful HD image into the channel's reusable library (capped at 40 files)."""
    try:
        folder = ROOT / channel
        folder.mkdir(parents=True, exist_ok=True)
        h = hashlib.sha1(image_path.read_bytes()).hexdigest()[:12]
        dst = folder / f"{channel}_{h}.jpg"
        if not dst.exists():
            im = ImageOps.fit(Image.open(image_path).convert("RGB"), (1080, 1920), Image.Resampling.LANCZOS)
            im.save(dst, format="JPEG", quality=92)
        files = sorted(folder.glob("*.jpg"), key=lambda f: f.stat().st_mtime)
        while len(files) > 40:
            files.pop(0).unlink(missing_ok=True)
    except Exception:
        pass

def fetch_pexels_or_library(channel: str, out_path: Path, size=(1080, 1920)) -> bool:
    """Try Pixabay HD, then Pexels HD, then reuse a random high-res image from the local library."""
    q = random.choice(CHANNEL_QUERIES.get(channel, CHANNEL_QUERIES["athar"]))

    pbkey = os.environ.get("PIXABAY_API_KEY", "").strip()
    if pbkey:
        try:
            url = f"https://pixabay.com/api/?key={urllib.parse.quote(pbkey)}&q={urllib.parse.quote(q)}&image_type=photo&orientation=vertical&per_page=15&safesearch=true"
            data = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "BarMX-AssetPool/1.0"}), timeout=20).read().decode("utf-8"))
            hits = data.get("hits") or []
            if hits:
                img_url = random.choice(hits).get("largeImageURL") or hits[0].get("webformatURL")
                raw = urllib.request.urlopen(urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
                tmp = Path(str(out_path) + ".pb")
                tmp.write_bytes(raw)
                ImageOps.fit(Image.open(tmp).convert("RGB"), size, Image.Resampling.LANCZOS).save(out_path, format="PNG")
                tmp.unlink(missing_ok=True)
                save_to_library(channel, Path(out_path))
                print(f"✅ Using Pixabay HD image for {channel}")
                return True
        except Exception as e:
            print(f"Pixabay fallback skipped ({channel}): {e}")

    pkey = os.environ.get("PEXELS_API_KEY", "").strip()
    if pkey:
        try:
            url = f"https://api.pexels.com/v1/search?query={urllib.parse.quote(q)}&orientation=portrait&per_page=15"
            data = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": pkey, "User-Agent": "BarMX-AssetPool/1.0"}), timeout=20).read().decode("utf-8"))
            photos = data.get("photos") or []
            if photos:
                img_url = random.choice(photos)["src"].get("large2x") or photos[0]["src"].get("original")
                raw = urllib.request.urlopen(urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
                tmp = Path(str(out_path) + ".px")
                tmp.write_bytes(raw)
                ImageOps.fit(Image.open(tmp).convert("RGB"), size, Image.Resampling.LANCZOS).save(out_path, format="PNG")
                tmp.unlink(missing_ok=True)
                save_to_library(channel, Path(out_path))
                print(f"✅ Using Pexels HD image for {channel}")
                return True
        except Exception as e:
            print(f"Pexels fallback skipped ({channel}): {e}")

    folder = ROOT / channel
    imgs = list(folder.glob("*.jpg")) + list(folder.glob("*.png"))
    if imgs:
        chosen = random.choice(imgs)
        ImageOps.fit(Image.open(chosen).convert("RGB"), size, Image.Resampling.LANCZOS).save(out_path, format="PNG")
        print(f"♻️ Reused HD library asset for {channel}: {chosen.name}")
        return True
    return False

if __name__ == "__main__":
    for ch in ("athar", "gaming", "barmx"):
        d = ROOT / ch; d.mkdir(parents=True, exist_ok=True)
        print(ch, "library count:", len(list(d.glob("*.*"))))
