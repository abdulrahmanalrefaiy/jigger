#!/usr/bin/env python3
"""Zero-cost SEO & Packaging Agent: scores title candidates and guarantees clean descriptions with hashtags."""
import json, re
from pathlib import Path

BRAND_BIBLE = Path("data/brand_bible.json")

DEFAULT_TAGS = {
    "athar": ["#أثر", "#قصص_قبل_النوم", "#تاريخ", "#فلسفة", "#حكايات"],
    "barmx": ["#BarManagement", "#Hospitality", "#Bartending", "#BarProfit", "#JIGGER"],
    "gaming": ["#Gaming", "#GameDesign", "#GameAI", "#GamingFacts", "#RefaiyGaming"],
}

_HOOK_WORDS_AR = ("لماذا", "كيف", "سر", "أغرب", "حقيقة", "قبل", "متى", "لأول", "مستحيل")
_HOOK_WORDS_EN = ("why", "how", "secret", "hidden", "truth", "never", "real", "breaks", "trick")

def _load_tags(channel: str) -> list:
    try:
        from studio_config import get_hashtags
        sc_tags = get_hashtags(channel)
        if sc_tags:
            return sc_tags
    except Exception:
        pass
    try:
        if BRAND_BIBLE.exists():
            data = json.loads(BRAND_BIBLE.read_text(encoding="utf-8"))
            tags = data.get(channel, {}).get("hashtags")
            if tags:
                return tags
    except Exception:
        pass
    return DEFAULT_TAGS.get(channel, ["#Video"])

def score_title(title: str, is_short: bool = False) -> int:
    t = (title or "").strip()
    if not t:
        return 0
    score = 50
    limit = 72 if is_short else 80
    if 28 <= len(t) <= limit:
        score += 20
    elif len(t) > limit:
        score -= 15
    low = t.lower()
    if any(w in t for w in _HOOK_WORDS_AR) or any(re.search(rf"\b{w}\b", low) for w in _HOOK_WORDS_EN):
        score += 15
    if "?" in t or "؟" in t or "..." in t:
        score += 8
    if t.count("!") > 2:
        score -= 10
    return max(0, min(100, score))

def pick_best_title(candidates: list, is_short: bool = False) -> str:
    clean = [re.sub(r"\s+", " ", str(c)).strip() for c in candidates if str(c).strip()]
    if not clean:
        return "New Story"
    return max(clean, key=lambda c: score_title(c, is_short=is_short))

def ensure_hashtags(description: str, channel: str, is_short: bool = False, min_tags: int = 5) -> str:
    try:
        from studio_config import is_addon_enabled
        if not is_addon_enabled('seo_hashtags', True):
            return (description or '').strip()[:4800]
    except Exception:
        pass
    desc = (description or "").strip()
    existing = set(re.findall(r"#\w+", desc))
    tags = _load_tags(channel)
    missing = [t for t in tags if t not in existing]
    if is_short and "#Shorts" not in existing and "#shorts" not in existing:
        missing.insert(0, "#Shorts")
    need = max(0, min_tags - len(existing))
    add = missing[:max(need, 1 if is_short and "#Shorts" not in existing else 0)]
    if add:
        desc = (desc + "\n\n" + " ".join(add)).strip()
    return desc[:4800]

if __name__ == "__main__":
    print("AR score:", score_title("لماذا نخاف من الصمت؟ السر النفسي الذي لا يخبرك به أحد"))
    print("EN pick:", pick_best_title(["Game AI info", "Why Modern Game AI Secretly Lies to You"]))
    print("DESC:\n", ensure_hashtags("A deep breakdown of hidden game physics.", "gaming", is_short=True))
