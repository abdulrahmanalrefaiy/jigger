#!/usr/bin/env python3
"""Free Pixabay photo fallback when Cloudflare AI / HF / Pollinations fail."""
import io, json, os, re, urllib.parse, urllib.request
from pathlib import Path

STOP = {
    "cinematic", "ultra", "detailed", "realistic", "photo", "photography", "4k", "8k",
    "hd", "epic", "dramatic", "lighting", "vertical", "horizontal", "aspect", "ratio",
    "no", "text", "watermark", "logo", "with", "and", "the", "for", "from", "into",
    "over", "under", "that", "this", "style", "anime", "art", "render", "octane",
    "unreal", "engine", "depth", "field", "bokeh", "sharp", "focus", "shot", "wide",
}

def _clean_query(prompt: str, max_words: int = 3) -> str:
    words = re.findall(r"[A-Za-z]{3,}", prompt or "")
    kept = [w.lower() for w in words if w.lower() not in STOP]
    if not kept:
        kept = ["night", "city"]
    return " ".join(kept[:max_words])

def fetch_pixabay_photo(prompt: str, out_path, orientation: str = "vertical", seed: int = 0) -> bool:
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        print("[pixabay_photo] PIXABAY_API_KEY missing")
        return False
    out_p = Path(out_path)
    queries = [_clean_query(prompt, 3), _clean_query(prompt, 2), "dark atmospheric background"]
    for q in queries:
        try:
            url = (
                "https://pixabay.com/api/"
                f"?key={urllib.parse.quote(key)}"
                f"&q={urllib.parse.quote(q)}"
                f"&image_type=photo&orientation={orientation}&safesearch=true&per_page=15"
            )
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                hits = json.loads(r.read().decode("utf-8")).get("hits") or []
            if not hits:
                continue
            pick = hits[abs(int(seed)) % len(hits)]
            img_url = pick.get("largeImageURL") or pick.get("webformatURL")
            if not img_url:
                continue
            ireq = urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(ireq, timeout=25) as ir:
                raw = ir.read()
            if len(raw) < 15_000:
                continue
            out_p.parent.mkdir(parents=True, exist_ok=True)
            try:
                from PIL import Image
                im = Image.open(io.BytesIO(raw)).convert("RGB")
                im.save(out_p, format="PNG")
            except Exception:
                out_p.write_bytes(raw)
            print(f"[pixabay_photo] OK ({q}) -> {out_p.name} ({out_p.stat().st_size} bytes)")
            return True
        except Exception as e:
            print(f"[pixabay_photo] query={q!r} error: {type(e).__name__}: {e}")
    return False
