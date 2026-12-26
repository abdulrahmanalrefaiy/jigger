#!/usr/bin/env python3
"""Smart, deduplicated, channel-aware Pixabay photo fallback for ALL channels."""
import json
import os
import random
import re
import time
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

CHANNEL_FALLBACKS = {
    "gaming": [
        "futuristic city night",
        "gaming setup lights",
        "sci fi corridor dark",
        "space galaxy nebula",
        "abstract digital tunnel",
        "cyber city rain",
        "volcano lava night",
        "virtual reality dark",
        "computer processor circuit",
        "neon street reflection",
    ],
    "barmx": [
        "cocktail bar dark",
        "bartender pouring drink",
        "whiskey glass ice",
        "restaurant kitchen chef",
        "espresso coffee machine",
        "wine cellar bottles",
        "bar counter glasses",
        "fine dining plating",
        "craft cocktail garnish",
        "cafe barista latte",
    ],
    "athar": [
        "ancient ruins sunset",
        "desert dunes night",
        "old library books",
        "astronomy telescope stars",
        "vintage map compass",
        "stone bridge fog",
        "courtyard arch lantern",
        "mountain observatory sky",
        "ancient museum artifacts",
        "wooden ship ocean",
        "night sky milky way",
        "historic castle twilight",
    ],
}

_USED_THIS_RUN = set()
_HISTORY_PATH = Path("data/used_pixabay_ids.json")
_RNG = random.SystemRandom()


def _detect_channel(prompt: str, channel: str = "") -> str:
    if channel in CHANNEL_FALLBACKS:
        return channel
    low = (prompt or "").lower()
    if any(k in low for k in ("minecraft", "game", "gaming", "loot", "boss", "npc", "player", "fps", "rpg", "cyber", "neon", "biome")):
        return "gaming"
    if any(k in low for k in ("bar ", "cocktail", "bartender", "pour", "kitchen", "restaurant", "chef", "espresso", "cafe", "menu", "recipe", "whiskey", "wine")):
        return "barmx"
    return "athar"


def _load_history() -> list:
    try:
        if _HISTORY_PATH.exists():
            data = json.loads(_HISTORY_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return [int(x) for x in data if str(x).isdigit()]
    except Exception:
        pass
    return []


def _save_history(ids: list) -> None:
    try:
        _HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
        # Keep most recent 800 IDs
        trimmed = ids[-800:]
        _HISTORY_PATH.write_text(json.dumps(trimmed), encoding="utf-8")
    except Exception:
        pass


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


def _fetch_hits(key: str, query: str, orient: str, page: int = 1, editors_choice: bool = False):
    ec = "&editors_choice=true" if editors_choice else ""
    url = (
        "https://pixabay.com/api/"
        f"?key={urllib.parse.quote(key)}"
        f"&q={urllib.parse.quote(query)}"
        f"&image_type=photo&orientation={orient}&safesearch=true&per_page=40&page={page}{ec}"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    return data.get("hits") or [], int(data.get("totalHits") or 0)


def fetch_pixabay_photo(prompt: str, out_path, orientation: str = "vertical", seed: int = 0, channel: str = "") -> bool:
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        print("[pixabay_photo] PIXABAY_API_KEY missing")
        return False

    orient = "vertical" if orientation == "vertical" else "horizontal"
    ch = _detect_channel(prompt, channel)

    history = _load_history()
    used_all = set(history) | _USED_THIS_RUN

    k3 = _extract_keywords(prompt, 3)
    k2 = _extract_keywords(prompt, 2)
    k1 = _extract_keywords(prompt, 1)

    fallbacks = list(CHANNEL_FALLBACKS[ch])
    _RNG.shuffle(fallbacks)

    candidates = []
    for q in [k3, k2, k1] + fallbacks[:6]:
        if q and q not in candidates:
            candidates.append(q)

    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    # Try two passes: first strictly exclude previously used IDs, then allow reuse only if exhausted
    for strict in (True, False):
        for q in candidates:
            try:
                page = _RNG.randint(1, 3) if strict else _RNG.randint(1, 4)
                hits, total = _fetch_hits(key, q, orient, page=page, editors_choice=False)
                if not hits and page > 1:
                    hits, total = _fetch_hits(key, q, orient, page=1, editors_choice=False)
                if not hits:
                    continue
                _RNG.shuffle(hits)
                if strict:
                    hits = [h for h in hits if int(h.get("id") or 0) not in used_all]
                if not hits:
                    continue
                for chosen in hits[:5]:
                    img_id = int(chosen.get("id") or 0)
                    img_url = chosen.get("largeImageURL") or chosen.get("webformatURL")
                    if not img_url:
                        continue
                    ireq = urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(ireq, timeout=25) as r:
                        blob = r.read()
                    if len(blob) < 12000:
                        continue
                    out_p.write_bytes(blob)
                    if img_id:
                        _USED_THIS_RUN.add(img_id)
                        if img_id not in used_all:
                            history.append(img_id)
                            _save_history(history)
                    print(f"[pixabay_photo] OK ch={ch} id={img_id} q={q!r} p={page} strict={strict} -> {out_p.name} ({len(blob)} bytes)")
                    return True
            except Exception as e:
                print(f"[pixabay_photo] q={q!r} error: {type(e).__name__}: {e}")
    return False
