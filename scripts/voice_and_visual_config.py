"""Shared voice delivery (Arabic dialects + warm English) and strict Latte Art visual guards."""

VOICE_PROFILES = {
    "athar": {
        "style": (
            "Warm, natural Levantine/Syrian-Lebanese storytelling tone (never stiff news-anchor Fusha). "
            "Use short breathing pauses, consistent single narrator voice from start to finish, "
            "no abrupt topic switches, no repeated syllables, and smooth natural cadence."
        ),
        "tts_rate": "-4%",
        "tts_pitch": "+0Hz",
    },
    "jigger": {
        "style": (
            "Relaxed, confident hospitality English — conversational and human, never robotic or overly formal. "
            "Natural contractions, crisp numbers, smooth transitions, consistent single voice."
        ),
        "tts_rate": "-2%",
        "tts_pitch": "+0Hz",
    },
    "gaming": {
        "style": (
            "Energetic yet natural conversational tone (no shouting or stiff announcer voice). "
            "Tight pacing, clean transitions, single consistent narrator."
        ),
        "tts_rate": "+2%",
        "tts_pitch": "+0Hz",
    },
}

LATTE_ART_POSITIVE_PROMPT = (
    "Extreme close-up macro shot inside a warm specialty coffee bar: barista hands carefully pouring "
    "silky steamed microfoam from a stainless steel pitcher into a dark ceramic espresso cup, forming "
    "crisp symmetrical rosette latte art over rich golden crema. Soft warm tungsten cafe lighting, "
    "shallow depth of field, wooden counter bokeh, photorealistic, vertical 9:16, no text, no watermarks."
)

LATTE_ART_NEGATIVE_TERMS = (
    "forest, trees, jungle, nature landscape, mountains, river, beach, outdoor park, cars, random objects, "
    "cartoon, blurry, distorted cup, extra hands, text overlay, watermark"
)

def build_safe_visual_prompt(raw_prompt: str, channel: str, is_latte_art: bool = False) -> str:
    text = (raw_prompt or "").strip()
    low = text.lower()
    if is_latte_art or any(k in low for k in ("latte", "crema", "microfoam", "espresso", "barista", "لاتيه")):
        return f"{LATTE_ART_POSITIVE_PROMPT} Subject detail: {text}. Avoid: {LATTE_ART_NEGATIVE_TERMS}."
    return f"{text}. Clean photorealistic vertical 9:16 frame, consistent lighting, avoid: {LATTE_ART_NEGATIVE_TERMS}."
