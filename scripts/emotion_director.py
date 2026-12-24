#!/usr/bin/env python3
"""Bilingual Emotion Director: dynamically adjusts TTS rate, pitch, and Kokoro speed per scene."""
import re

_AR_SAD = ("حزن", "بكاء", "دموع", "فقد", "وداع", "موت", "مات", "ظلام", "وحيد", "وحدة", "ألم", "حسرة", "خسر", "انكسار", "صمت", "تعب", "غادر", "رحل", "يأس")
_AR_TENSE = ("خطر", "فجأة", "صدمة", "سر", "ممنوع", "احذر", "خوف", "رعب", "معركة", "هروب", "كارثة", "لكن", "توقف", "انتبه", "ظل", "همس", "حرب", "قاتل", "سقط")
_AR_EXCITED = ("مذهل", "مستحيل", "انتصار", "نار", "انطلق", "الآن", "أخيراً", "عظيم", "اكتشف", "ثورة", "سرعة", "مفاجأة", "ضخم", "أقوى", "أفضل", "لحظة")
_AR_JOY = ("فرح", "ابتسم", "سعادة", "أمل", "نور", "نجاح", "حب", "جميل", "دافئ", "سلام", "راحة", "ضحك", "فاز", "بداية", "حلم")

_EN_SAD = ("sad", "cry", "tears", "lost", "goodbye", "alone", "pain", "hurt", "empty", "broke", "death", "died", "gone", "quiet", "sorry", "regret", "fail", "missed")
_EN_TENSE = ("danger", "suddenly", "shock", "secret", "warning", "stop", "fear", "trap", "mistake", "losing", "bleeding", "hidden", "before", "never", "caught", "twist", "dead")
_EN_EXCITED = ("insane", "crazy", "unreal", "boom", "now", "finally", "massive", "huge", "broken", "overpowered", "wild", "fastest", "first", "secret", "hack", "profit", "double", "win")
_EN_JOY = ("happy", "smile", "joy", "hope", "light", "love", "clean", "smooth", "easy", "save", "perfect", "freedom", "best", "proud", "calm")

_EDGE_PROSODY = {
    "excited": ("+9%", "+3Hz"),
    "joy": ("+4%", "+2Hz"),
    "tense": ("-5%", "-2Hz"),
    "sad": ("-11%", "-3Hz"),
    "calm": ("-4%", "-1Hz"),
}

_KOKORO_SPEED = {
    "excited": 1.11,
    "joy": 1.05,
    "tense": 0.97,
    "sad": 0.91,
    "calm": 1.00,
}

def detect_emotion(text: str, is_arabic: bool = False) -> str:
    t = (text or "").strip().lower()
    if not t:
        return "calm"
    if is_arabic:
        if any(w in t for w in _AR_SAD): return "sad"
        if any(w in t for w in _AR_EXCITED) or t.count("!") >= 1: return "excited"
        if any(w in t for w in _AR_TENSE): return "tense"
        if any(w in t for w in _AR_JOY): return "joy"
        return "calm"
    if any(re.search(rf"\b{w}\b", t) for w in _EN_SAD): return "sad"
    if any(re.search(rf"\b{w}\b", t) for w in _EN_EXCITED) or t.count("!") >= 1: return "excited"
    if any(re.search(rf"\b{w}\b", t) for w in _EN_TENSE): return "tense"
    if any(re.search(rf"\b{w}\b", t) for w in _EN_JOY): return "joy"
    return "calm"

def get_edge_prosody(text: str, is_arabic: bool = False, default_rate: str = "+0%", default_pitch: str = "+0Hz"):
    emo = detect_emotion(text, is_arabic=is_arabic)
    rate, pitch = _EDGE_PROSODY.get(emo, (default_rate, default_pitch))
    return emo, rate, pitch

def get_kokoro_speed(text: str, base_speed: float = 1.0) -> tuple:
    emo = detect_emotion(text, is_arabic=False)
    target = _KOKORO_SPEED.get(emo, 1.0)
    speed = round(max(0.85, min(1.18, (target + base_speed) / 2.0)), 2)
    return emo, speed
