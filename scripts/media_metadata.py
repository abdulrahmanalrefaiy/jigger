"""Brand-aware metadata rules shared by the scheduled media pipelines."""

import re
import unicodedata


PROFILES = {
    "athar_short": {
        "brand": "أثر",
        "audience": "Arabic-speaking viewers seeking cinematic historical stories",
        "voice": "warm, concise Modern Standard Arabic with light diacritics",
        "title_suffix": "| أثر #Shorts",
        "title_limit": 75,
        "description_intro": "حكاية قصيرة من التاريخ العربي والإنساني",
        "cta": "اشترك في قناة أثر، واكتب لنا اللحظة التي بقيت في ذاكرتك.",
        "hashtags": "#أثر #أنمي_تاريخي #قصص_تاريخية #shorts",
    },
    "athar_story": {
        "brand": "أثر",
        "audience": "Arabic-speaking listeners looking for calm, historically grounded bedtime stories",
        "voice": "gentle, immersive Modern Standard Arabic with light diacritics",
        "title_suffix": "| أثر",
        "title_limit": 85,
        "description_intro": "حكاية تاريخية هادئة من قناة أثر",
        "cta": "اشترك في قناة أثر، وشاركنا في التعليقات الفكرة التي ستأخذها معك إلى النوم.",
        "hashtags": "#أثر #قصة_قبل_النوم #أنمي_تاريخي #تاريخ",
    },
    "jigger": {
        "brand": "BarMX JIGGER",
        "audience": "American bar, cafe, and hospitality managers",
        "voice": "crisp, practical American English from an experienced bar manager",
        "title_suffix": "#Shorts",
        "title_limit": 80,
        "description_intro": "Practical bar and cafe operations, pour-cost, and inventory advice",
        "cta": "Try BarMX JIGGER free for 2 months: https://barmx.pages.dev/",
        "hashtags": "#barmanagement #bartender #pourcost #barinventory #barmx #shorts",
    },
    "viral_gaming": {
        "brand": "Refaiy Gaming",
        "audience": "English-speaking gaming fans who enjoy fast, fact-led debate",
        "voice": "energetic, curious two-speaker banter with a sharp insider response",
        "title_suffix": "#Shorts",
        "title_limit": 65,
        "description_intro": "A fast gaming fact, debate, and cinematic short from Refaiy Gaming",
        "cta": "Subscribe to @refaiygaming2027 and drop your take in the comments.",
        "hashtags": "#Gaming #AI #Shorts",
    },
}

_TITLE_STOP_WORDS = {
    "a", "an", "and", "are", "for", "from", "how", "in", "is", "it", "of",
    "on", "or", "the", "to", "was", "why", "with", "shorts", "story", "gaming",
    "أثر", "في", "من", "على", "عن", "كيف", "ما", "قصة", "حكاية", "قبل",
}
_DESCRIPTION_STOP_WORDS = _TITLE_STOP_WORDS | {
    "you", "your", "this", "that", "with", "subscribe", "comments", "comment",
    "channel", "اشترك", "قناة", "شاركنا", "التعليقات",
}


class DuplicateMetadataError(ValueError):
    """Raised when generated metadata is too similar to a recent publication."""

    def __init__(self, message, title="", description=""):
        super().__init__(message)
        self.title = title
        self.description = description


def history_entry(row):
    metrics = row.get("metrics") or {}
    title = metrics.get("title")
    if not title:
        title = str(row.get("task_title") or "").split(": ", 1)[-1]
    description = metrics.get("description") or ""
    topic = row.get("research_notes") or ""
    return f"TITLE: {title}\nDESCRIPTION: {description}\nTOPIC: {topic}"


def prompt_guidance(project):
    profile = PROFILES[project]
    return (
        f"Brand: {profile['brand']}. Audience: {profile['audience']}. "
        f"Voice: {profile['voice']}. Write a fresh, topic-specific title and description every run. "
        f"Title must be at most {profile['title_limit']} characters and include "
        f"'{profile['title_suffix']}'. Do not reuse recent titles or descriptions. "
        "The description must explain this video's actual subject, include a natural project-specific CTA, "
        "and avoid unsupported claims. Return both title and description as separate JSON fields."
    )


def _tokens(text, stop_words):
    normalized = unicodedata.normalize("NFKD", str(text).casefold())
    normalized = "".join(char for char in normalized if not unicodedata.combining(char))
    normalized = re.sub(r"[أإآٱ]", "ا", normalized)
    tokens = re.findall(r"[a-z0-9\u0600-\u06ff]+", normalized)
    return {token for token in tokens if len(token) > 1 and token not in stop_words}


def _similarity(left, right, stop_words):
    left_tokens = _tokens(left, stop_words)
    right_tokens = _tokens(right, stop_words)
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / max(len(left_tokens), len(right_tokens))


def _history_values(entry, field):
    if isinstance(entry, dict):
        if field == "title":
            return [entry.get("title", "")]
        return [entry.get("description", "")]
    text = str(entry)
    marker = re.search(
        rf"(?:^|\n){field.upper()}:\s*(.*?)(?=\n(?:TITLE|DESCRIPTION|TOPIC):|\Z)",
        text,
        flags=re.DOTALL,
    )
    if marker:
        return [marker.group(1).strip()]
    if field == "title":
        legacy_title = text.split("|", 1)[0].strip()
        if ": " in legacy_title:
            legacy_title = legacy_title.rsplit(": ", 1)[-1].strip()
        return [legacy_title]
    return []


def _fit_title(title, suffix, max_length):
    title = re.sub(r"\s+", " ", str(title or "")).strip(" |")
    if suffix and suffix.casefold() in title.casefold():
        title = re.sub(re.escape(suffix), "", title, flags=re.IGNORECASE).strip(" |")
    if "#shorts" in suffix.casefold():
        title = re.sub(r"\s*#shorts\b", "", title, flags=re.IGNORECASE).strip(" |")
    base_suffix = re.sub(r"\s*#shorts\b", "", suffix, flags=re.IGNORECASE).strip(" |")
    while base_suffix and title.casefold().endswith(base_suffix.casefold()):
        title = title[:-len(base_suffix)].rstrip(" |:-")
    title = f"{title} {suffix}".strip() if suffix else title
    if len(title) <= max_length:
        return title
    suffix = suffix if suffix.casefold() in title.casefold() else ""
    prefix_limit = max_length - len(suffix) - (1 if suffix else 0)
    prefix = title[:max(0, prefix_limit)].rsplit(" ", 1)[0].rstrip(" |:-")
    return f"{prefix} {suffix}".strip() if suffix else prefix


def _ensure_unique(project, title, description, history):
    for item in history:
        for old_title in _history_values(item, "title"):
            if old_title and _similarity(title, old_title, _TITLE_STOP_WORDS) >= 0.8:
                raise DuplicateMetadataError(
                    f"Generated title is too similar to a recent {project} title",
                    title=title,
                    description=description,
                )
        for old_description in _history_values(item, "description"):
            if old_description and _similarity(description, old_description, _DESCRIPTION_STOP_WORDS) >= 0.84:
                raise DuplicateMetadataError(
                    f"Generated description is too similar to a recent {project} description",
                    title=title,
                    description=description,
                )


def finalize_metadata(project, title, description, topic, history):
    profile = PROFILES[project]
    title = str(title or "").strip() or str(topic or "").strip()
    title = _fit_title(title, profile["title_suffix"], profile["title_limit"])
    if not title:
        raise ValueError(f"{project} title is empty after formatting")

    description = re.sub(r"\n{3,}", "\n\n", str(description or "")).strip()
    if not description:
        description = f"{profile['description_intro']}: {topic}".strip()
    description_for_uniqueness = description
    if topic and topic.casefold() not in description.casefold():
        description = f"{description}\n\nموضوع هذا الفيديو: {topic}" if project.startswith("athar") else (
            f"{description}\n\nThis video covers: {topic}"
        )
    if profile["cta"].casefold() not in description.casefold():
        description = f"{description}\n\n{profile['cta']}"
    if profile["hashtags"].casefold() not in description.casefold():
        description = f"{description}\n\n{profile['hashtags']}"
    reserved = len(profile["cta"]) + len(profile["hashtags"]) + 8
    description = description[:4800 - reserved].rstrip()
    if profile["cta"].casefold() not in description.casefold():
        description = f"{description}\n\n{profile['cta']}"
    if profile["hashtags"].casefold() not in description.casefold():
        description = f"{description}\n\n{profile['hashtags']}"
    _ensure_unique(project, title, description_for_uniqueness, history)
    return title, description
