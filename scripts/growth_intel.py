#!/usr/bin/env python3
"""Zero-cost Growth Intel: anti-repetition hooks, rotating formats, and retention rules."""
import datetime
import json
import random
from pathlib import Path

YT_STATS = Path("data/yt_stats.json")
CONTENT_QUEUE = Path("data/content_queue.json")
_RNG = random.SystemRandom()

WEEKLY_SERIES = {
    "athar": [
        "اختراعات سبقت عصرها",
        "ألغاز الهندسة القديمة",
        "اكتشافات غيّرت العالم",
        "أماكن حقيقية حيّرت العلماء",
        "أخطاء صغيرة صنعت إنجازات كبرى",
        "رحلات رسمت خرائط العالم",
    ],
    "barmx": [
        "Restaurant & Bar Profit Leaks (mention barmx.com/calculators naturally)",
        "60-Second Pre-Shift Checks (mention barmx.com/audit naturally)",
        "Menu & Pour Cost Breakdowns (mention barmx.com/guides naturally)",
    ],
    "gaming": [
        "Game Design Secrets",
        "Player Psychology Tricks",
        "Hidden Math Behind Hit Games",
        "Broken Mechanics That Changed Gaming",
        "Why Iconic Levels Never Age",
        "AI & Physics Secrets in Modern Games",
    ],
}

CHANNEL_IDS = {
    "athar": "UCvZvZ1DbkS7L9rF2RiFEc4A",
    "barmx": "UCnRFomCfGaUZC37W98h6ouw",
    "gaming": "UCZcRKiIJDu33JlY2_sBYWDA",
}

ROTATING_ANGLES_AR = [
    "مفارقة صادمة: ابدأ فوراً بحقيقة متناقضة أو رقم غير متوقع في أول جملة بلا أي تمهيد.",
    "لغز وتأجيل الكشف: افتح بتفصيل غامض لم يفسّره أحد في البداية، ولا تكشف الإجابة إلا في آخر 20% من الفيديو.",
    "داخل اللحظة الحاسمة (POV): ضع المشاهد مباشرة وسط 5 ثوانٍ مصيرية قبل لحظة الفشل أو الاكتشاف.",
    "كشف اعتقاد خاطئ: ابدأ بعبارة تكسر فكرة يظنها الجميع صحيحة ثم أثبت العكس بدليل ملموس.",
    "التفصيل المخفي: ركّز على جزء صغير جداً يتجاهله الناس لكنه هو السبب الحقيقي وراء الحدث الكبير.",
    "مقارنة حادة قبل وبعد: اعرض نقيضين متباعدين في الثواني الأولى ثم اشرح ما الذي قلب الموازين.",
]

ROTATING_ANGLES_EN = [
    "Paradox Hook: open straight with a shocking contradiction or hard number in sentence 1 (zero warm-up).",
    "Mystery Loop: start with one unexplained clue and withhold the payoff until the final 20%.",
    "Inside the Moment (POV): drop the viewer directly into the tense 5 seconds right before disaster or breakthrough.",
    "Myth-Buster: shatter one popular assumption immediately, then prove the real reason with a concrete example.",
    "Hidden Leak / Mechanic: expose one tiny overlooked detail that secretly controls the entire outcome.",
    "Before vs After Contrast: open on two sharp extremes side by side, then reveal what actually flipped the result.",
]


def get_top_winners(channel: str, limit: int = 5) -> list:
    if not YT_STATS.exists():
        return []
    try:
        data = json.loads(YT_STATS.read_text(encoding="utf-8"))
        cid = CHANNEL_IDS.get(channel, "")
        for ch in data.get("channels", []):
            title = (ch.get("title") or "").lower()
            match = (
                (cid and ch.get("channel_id") == cid)
                or (channel == "athar" and "أثر" in title)
                or (channel == "barmx" and ("barmx" in title or "jigger" in title))
                or (channel == "gaming" and ("gaming" in title or "refaiy" in title))
            )
            if match:
                vids = [v for v in ch.get("videos", []) if v.get("title")]
                vids.sort(key=lambda x: int(x.get("views", 0) or 0), reverse=True)
                return [(v["title"], int(v.get("views", 0) or 0)) for v in vids[:limit]]
    except Exception as e:
        print(f"[growth_intel] yt_stats read skipped: {e}")
    return []


def get_recent_titles(channel: str, limit: int = 8) -> list:
    if not YT_STATS.exists():
        return []
    try:
        data = json.loads(YT_STATS.read_text(encoding="utf-8"))
        cid = CHANNEL_IDS.get(channel, "")
        for ch in data.get("channels", []):
            title = (ch.get("title") or "").lower()
            match = (
                (cid and ch.get("channel_id") == cid)
                or (channel == "athar" and "أثر" in title)
                or (channel == "barmx" and ("barmx" in title or "jigger" in title))
                or (channel == "gaming" and ("gaming" in title or "refaiy" in title))
            )
            if match:
                vids = [v.get("title", "").strip() for v in ch.get("videos", []) if v.get("title")]
                return vids[:limit]
    except Exception:
        pass
    return []


def get_fresh_trends(channel: str, limit: int = 3) -> list:
    if not CONTENT_QUEUE.exists():
        return []
    out = []
    try:
        q = json.loads(CONTENT_QUEUE.read_text(encoding="utf-8"))
        items = q.get(channel, []) if isinstance(q, dict) else q
        for it in items:
            if isinstance(it, dict):
                t = it.get("title") or it.get("topic") or ""
                if it.get("status") not in ("published", "done") and t:
                    out.append(t.strip())
            elif isinstance(it, str) and it.strip():
                out.append(it.strip())
            if len(out) >= limit:
                break
    except Exception as e:
        print(f"[growth_intel] queue read skipped: {e}")
    return out


def build_growth_context(channel: str) -> str:
    """Returns rotating storytelling format, retention rules, and anti-repetition guardrails."""
    recent = get_recent_titles(channel, limit=6)
    trends = get_fresh_trends(channel, limit=3)
    parts = []
    _slist = WEEKLY_SERIES.get(channel, [])
    _week = datetime.date.today().isocalendar()[1]; _series = _slist[_week % len(_slist)] if _slist else ""

    if channel == "athar":
        angle = _RNG.choice(ROTATING_ANGLES_AR)
        parts.append(f"تنويع إلزامي لهذه الحلقة — استخدم هذا القالب فقط: {angle}")
        parts.append(
            "قواعد كسر الملل: ممنوع تماماً المقدمات البطيئة مثل (أهلاً بكم، في هذا الفيديو، في حكاية، كان يا ما كان). "
            "ابدأ مباشرة بأقوى لحظة أو معلومة خلال أول ثانيتين. نوّع طول الجمل (جملة قصيرة حادة كل 5-7 ثوانٍ). "
            "أنهِ الشورت بجملة تعود بذكاء للفكرة الافتتاحية (Loop). "
            "حافظ على السرد إنسانياً وعلمياً وتاريخياً بعيداً عن الدين والوعظ. قدّم تفاصيل ملموسة (أماكن، آليات عمل، أسباب ونتائج واضحة) بلا تعميمات فارغة. ممنوع اختراع اقتباسات أو أرقام أو تواريخ غير مؤكدة؛ عند عدم اليقين استخدم صياغة دقيقة مثل (تُشير الروايات / غالباً). أسلوب الأداء الصوتي (مهم جداً): اكتب بلغة حكواتي عايش اللحظة ومو مثل مذيع راديو يقرأ جريدة — ممنوع تماماً عبارات نشرات الأخبار (ومن الجدير بالذكر، في إطار، علاوة على ذلك، تجدر الإشارة). استخدم وقفات تشويق طبيعية (...) قبل الحقائق المفاجئة أو التحولات الدرامية ليأخذ الصوت نَفَساً حقيقياً، وجُمل قصيرة متوترة في اللحظات الحاسمة وجُمل دافئة هادئة في لحظات التأمل، مع تشكيل خفيف دقيق على الكلمات الملتبسة فقط وإملاء عربي سليم 100%."
        )
        if recent:
            parts.append("عناوين نُشرت مؤخراً (تجنّب تكرار نفس الموضوع أو نفس الافتتاحية): " + " | ".join(recent))
    else:
        angle = _RNG.choice(ROTATING_ANGLES_EN)
        parts.append(f"MANDATORY FORMAT ROTATION for this video — use ONLY this angle: {angle}")
        parts.append(
            "ANTI-BOREDOM RETENTION RULES: NEVER open with slow/generic intros ('Hey guys', 'Did you know', 'Welcome back', 'Today we look at'). "
            "Hook in the first 1.8 seconds with a concrete number, tension, or surprise. "
            "Add a pattern interrupt every 5-7 seconds (short punchy sentence, unexpected stat, or sharp contrast). "
            "For Shorts, craft the final line so it loops naturally back into line 1. DEPTH & ANTI-HALLUCINATION: include concrete steps, mechanisms, or real-world examples — zero vague filler. Never invent fake quotes, statistics, or dates; qualify uncertain details accurately."
        )
        if recent:
            parts.append("RECENTLY PUBLISHED (do NOT clone their angle, hook, or phrasing): " + " | ".join(recent))

    if _series:
        if channel == "athar":
            parts.append(f"السلسلة الأسبوعية المقترحة لهذه الحلقة: «{_series}». اجعل الكلمة الأهم بالعنوان في أول 40 حرفاً للموبايل، وأضف سؤال نقاش قصير في الوصف لتشجيع التعليقات.")
        else:
            parts.append(f"SERIES PACKAGING: frame under '{_series}'. Put the highest-curiosity words in the first 40 characters of the title for mobile, and include 1 short debate question for the description/pinned comment.")
    if trends:
        parts.append("FRESH LIVE TRENDS (use as a fresh angle only if relevant, never copy verbatim): " + "; ".join(trends))

    return " ".join(parts) + " "


def safe_growth_prompt(channel: str) -> str:
    try:
        return build_growth_context(channel)
    except Exception as e:
        print(f"[growth_intel] fallback empty: {e}")
        return ""
