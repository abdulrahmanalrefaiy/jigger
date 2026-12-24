#!/usr/bin/env python3
"""Pre-render Script Critic Agent ($0 local quality gate)."""
import json, re
from pathlib import Path

BRAND_BIBLE = Path("data/brand_bible.json")
_HOOK_AR = ("لماذا", "كيف", "سر", "تخيل", "هل", "قبل", "لم يكن", "في لحظة", "الحقيقة")
_HOOK_EN = ("why", "how", "secret", "imagine", "never", "nobody", "truth", "most people", "stop")
_EMO_AR = ("خوف", "حزن", "فرح", "صمت", "دموع", "أمل", "وجع", "نار", "قلب", "شوق", "وحدة", "غضب", "مفاجأة")
_EMO_EN = ("fear", "regret", "joy", "silence", "secret", "brutal", "shocking", "mistake", "lost", "love", "win", "pain", "money")

def _load_banned(channel: str) -> list:
    try:
        if BRAND_BIBLE.exists():
            return json.loads(BRAND_BIBLE.read_text(encoding="utf-8")).get(channel, {}).get("banned_phrases", [])
    except Exception:
        pass
    return []

def critique_script(text: str, channel: str = "athar") -> dict:
    try:
        from studio_config import is_addon_enabled
        if not is_addon_enabled('script_critic', True):
            return {'score': 100, 'passed': True, 'issues': ['disabled_by_config'], 'stats': {}}
    except Exception:
        pass
    raw = (text or "").strip()
    if len(raw) < 40:
        return {"score": 0, "passed": False, "issues": ["script_too_short"], "stats": {"chars": len(raw)}}
    sents = [s.strip() for s in re.split(r"(?<=[.!؟?…\n])\s+", raw) if len(s.strip()) > 3]
    issues, score = [], 100
    hook = sents[0].lower() if sents else raw[:120].lower()
    if not (any(w in hook for w in _HOOK_AR) or any(re.search(rf"\b{w}\b", hook) for w in _HOOK_EN) or ("؟" in hook or "?" in hook)):
        score -= 15; issues.append("weak_opening_hook")
    lengths = [len(s.split()) for s in sents]
    if len(lengths) >= 4:
        avg = sum(lengths) / len(lengths)
        if sum((x - avg) ** 2 for x in lengths) / len(lengths) < 4.0:
            score -= 10; issues.append("monotone_sentence_pacing")
        if max(lengths) > 42:
            score -= 10; issues.append("overly_long_sentence")
    low = raw.lower()
    emo_hits = sum(1 for w in _EMO_AR if w in raw) + sum(1 for w in _EMO_EN if re.search(rf"\b{w}\b", low))
    if emo_hits == 0:
        score -= 15; issues.append("low_emotional_charge")
    norm_sents = [re.sub(r"\W+", "", s.lower()) for s in sents if len(s) > 15]
    if len(norm_sents) != len(set(norm_sents)):
        score -= 12; issues.append("repeated_sentence_detected")
    banned_hits = [p for p in _load_banned(channel) if p.lower() in low]
    if banned_hits:
        score -= min(25, 10 * len(banned_hits)); issues.append(f"banned_phrases:{','.join(banned_hits)}")
    score = max(0, min(100, score))
    return {"score": score, "passed": score >= 65 and not banned_hits, "issues": issues,
            "stats": {"sentences": len(sents), "emotion_hits": emo_hits, "banned_hits": len(banned_hits)}}
