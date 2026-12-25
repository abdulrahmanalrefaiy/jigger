#!/usr/bin/env python3
"""Smart Pixabay photo fallback when Cloudflare AI / HF / Pollinations fail."""
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

STOP_WORDS = {
    "wide", "establishing", "shot", "shots", "close", "closeup", "medium", "aerial",
    "overhead", "angle", "frame", "frames", "film", "cinema", "cinematic", "scene",
    "scenes", "view", "views", "focus", "depth", "field", "camera", "lens", "pan",
    "zoom", "slow", "smooth", "vertical", "horizontal", "portrait", "landscape",
    "ratio", "anime", "historical", "studio", "ghibli", "makoto", "shinkai",
    "inspired", "cohesive", "palette", "cyberpunk", "neon", "high", "quality",
    "contrast", "style", "aesthetic", "illustration", "illustrated", "painting",
    "painterly", "digital", "art", "artwork", "render", "rendered", "realistic",
    "photorealistic", "hyperrealistic", "hdr", "ultra", "detailed", "masterpiece",
    "text", "watermark", "logo", "subtitles", "caption", "captions", "deformed",
    "distorted", "blurry", "ugly", "bad", "face", "faces", "hands", "fingers",
    "with", "and", "the", "for", "from", "that", "this", "into", "over", "under",
    "near", "same", "very", "more", "most", "some", "such", "also", "then", "than",
    "when", "where", "while", "without", "not", "none", "only", "just", "one",
    "two", "three", "four", "five", "soft", "warm", "cool", "dark", "light",
    "glow", "glowing", "atmospheric", "dramatic", "moody", "lighting", "background",
    "foreground", "composition", "rich", "color", "colors", "colour", "tones",
}

FALLBACK_QUERIES = [
    "ancient architecture twilight",
    "desert canyon sunset",
    "old library candle",
    "night sky stars",
    "dark atmospheric background",
]


def _extract_keywords(prompt: str, max_words: int = 3) -> str:
    raw = re.findall(r"[A-Za-z]{3,}", (prompt or "").lower())
    picked, seen = [], set()
    for w in raw:
        if w in STOP_WORDS or w in seen:
            continue
        seen.add(w)
        picked.append(w)
        if len(picked) >= max_words:
            break
    return " ".join(picked)


def _fetch_hits(key: str, query: str, orient: str, editors_choice: bool):
    ec = "&editors_choice=true" if editors_choice else ""
    url = (
        "https://pixabay.com/api/"
        f"?key={urllib.parse.quote(key)}"
        f"&q={urllib.parse.quote(query)}"
        f"&image_type=photo&orientation={orient}&safesearch=true&per_page=10{ec}"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    return data.get("hits") or []


def fetch_pixabay_photo(prompt: str, out_path, orientation: str = "vertical", seed: int = 0) -> bool:
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        print("[pixabay_photo] PIXABAY_API_KEY missing")
        return False

    orient = "vertical" if orientation == "vertical" else "horizontal"
    candidates = []
    for q in [_extract_keywords(prompt, 3), _extract_keywords(prompt, 2), _extract_keywords(prompt, 1)] + FALLBACK_QUERIES:
        if q and q not in candidates:
            candidates.append(q)

    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    for q in candidates:
        for ec in (True, False):
            try:
                hits = _fetch_hits(key, q, orient, ec)
                if not hits:
                    continue
                chosen = hits[abs(int(seed or 0)) % len(hits)]
                img_url = chosen.get("largeImageURL") or chosen.get("webformatURL")
                if not img_url:
                    continue
                ireq = urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(ireq, timeout=25) as r:
                    blob = r.read()
                if len(blob) < 12000:
                    continue
                out_p.write_bytes(blob)
                print(f"[pixabay_photo] OK ({q!r}, ec={ec}) -> {out_p.name} ({len(blob)} bytes)")
                return True
            except Exception as e:
                print(f"[pixabay_photo] query={q!r} ec={ec} error: {type(e).__name__}: {e}")
    return False
