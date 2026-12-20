#!/usr/bin/env python3
"""Standalone AI Episode Writer for Long-Form Scientific/Historical Dark-Comedy Documentaries."""
import argparse
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib import request

SYSTEM_PROMPT = (
    "أنت كاتب سيناريو وثائقي عربي ساخر بأسلوب قريب من الدحيح وقنوات ماذا لو. "
    "اكتب بالعربية الفصحى السلسة الممزوجة بلمسات عامية عربية خفيفة وكوميديا سوداء ذكية ومعلومات علمية/تاريخية حقيقية ودقيقة. "
    "أعد JSON فقط بدون أي نص خارجه أو markdown."
)


def build_user_prompt(topic, target_minutes, chapters):
    words_per_chapter = max(140, int((target_minutes * 125) / chapters))
    return f"""اكتب حلقة وثائقية طويلة مبنية على قصص وحقائق تاريخية أو علمية حقيقية وموثقة بعنوان/موضوع: "{topic}".
المدة المستهدفة: تقريباً {target_minutes} دقيقة مقسمة على {chapters} فصول متماسكة (حوالي {words_per_chapter} كلمة سردية في كل فصل).
الشروط:
- ابدأ بخطاف صادم وطريف (Cold Open) من اللحظة الأولى.
- امزج الحقائق العلمية/التاريخية الغريبة بسخرية سوداء هادئة ومقارنات يومية قريبة من الناس.
- كل فصل يحتوي على عدة مشاهد (scenes) قصيرة وواضحة للتبديل البصري.
- أعد الناتج بصيغة JSON مطابقة تماماً لهذا الشكل:
{{
  "id": "ep_short_slug",
  "title": "عنوان جذاب للحلقة",
  "genre": "science_history_dark_comedy",
  "language": "ar",
  "scenes": [
    {{
      "chapter": 1,
      "narration": "نص السرد الصوتي المشوق...",
      "visual_prompt": "English cinematic 4k prompt describing the scene",
      "visual_keywords": "2-3 concrete English stock video search words matching this exact narration",
      "accent": [210, 145, 70],
      "motion": "zoom_in"
    }}
  ]
}}"""


def _extract_json(text):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if m:
        text = m.group(1)
    else:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            text = text[start:end + 1]
    data = json.loads(text)
    if not data.get("scenes"):
        raise ValueError("AI response missing 'scenes'")
    return data


def _http_json(url, payload, headers, timeout=180):
    req = request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json", **headers}, method="POST")
    with request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def try_groq(prompt):
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        return None
    res = _http_json(
        "https://api.groq.com/openai/v1/chat/completions",
        {"model": "llama-3.3-70b-versatile", "temperature": 0.8, "max_tokens": 8000,
         "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]},
        {"Authorization": f"Bearer {key}"},
    )
    return _extract_json(res["choices"][0]["message"]["content"])


def try_openrouter(prompt):
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not key:
        return None
    res = _http_json(
        "https://openrouter.ai/api/v1/chat/completions",
        {"model": "google/gemini-2.0-flash-001", "temperature": 0.8,
         "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]},
        {"Authorization": f"Bearer {key}"},
    )
    return _extract_json(res["choices"][0]["message"]["content"])


def try_gemini(prompt):
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={key}"
    res = _http_json(url, {"contents": [{"parts": [{"text": SYSTEM_PROMPT + "\n\n" + prompt}]}], "generationConfig": {"temperature": 0.8}}, {})
    return _extract_json(res["candidates"][0]["content"]["parts"][0]["text"])


def fallback_episode(topic):
    return {
        "id": "ep_great_emu_war",
        "title": f"حين أعلنت أستراليا الحرب على الطيور... وخسرت! ({topic or 'أغرب حرب في التاريخ'})",
        "genre": "science_history_dark_comedy",
        "language": "ar",
        "scenes": [
            {"chapter": 1, "narration": "تخيّل معي يا صديقي إنك دولة كاملة، جيش نظامي، ميزانية دفاع، ومدافع رشاشة... وتطلع في الآخر خسران حرب رسمية ضد شوية طيور ما بتعرف تطير أصلاً. أيوه، دي مش نكتة إنترنت، دي حرب الإيمو العظيمة في أستراليا سنة ألف وتسعمية واتنين وتلاتين.", "visual_prompt": "Cinematic 4k Australian outback at sunset", "accent": [210, 145, 70], "motion": "zoom_in"},
            {"chapter": 2, "narration": "القصة بدأت بعد الحرب العالمية الأولى: الجنود القدامى أخذوا أراضي يزرعوها قمح. الجفاف ضرب، الأسعار انهارت، وفجأة وصل حوالي عشرين ألف طائر إيمو جيعانين ومقتنعين إن مزارع القمح دي بوفيه مفتوح بدون حجز مسبق.", "visual_prompt": "Vintage wheat farm ruined by drought", "accent": [175, 120, 65], "motion": "zoom_out"},
            {"chapter": 3, "narration": "الحكومة فكرت بحل عبقري: ليه نصلح السياج لما فينا نبعت مدفعين رشاشين من طراز لويس وعشرة آلاف طلقة؟ الرائد ميريديث دخل المعركة بثقة، بس اكتشف بسرعة إن الطيور بتستخدم تكتيكات حرب عصابات أذكى من نص جنرالات أوروبا.", "visual_prompt": "1930s desert expedition truck in red dust", "accent": [185, 85, 65], "motion": "zoom_in"},
            {"chapter": 4, "narration": "والخلاصة المضحكة المبكية؟ بعد آلاف الطلقات، الخسائر في صفوف الطيور كانت محرجة لدرجة إن البرلمان نفسه اتكسف. عشان كده في أي يوم تحس فيه إن خطتك مش شغالة، افتكر إن في جيش حديث اتغلب من طائر وزنه أربعين كيلو ومخه قد حبة الجوز.", "visual_prompt": "Twilight sky over vast desert plains", "accent": [90, 130, 165], "motion": "zoom_out"},
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic", default="أغرب حدث تاريخي حقيقي يثبت إن البشرية أحياناً بتحارب نفسها")
    parser.add_argument("--minutes", type=int, default=15)
    parser.add_argument("--chapters", type=int, default=0)
    parser.add_argument("--out", default="films/data/current_episode.json")
    args = parser.parse_args()

    target_min = max(3, min(60, args.minutes))
    chapters = args.chapters if args.chapters > 0 else max(4, min(14, round(target_min / 4)))
    prompt = build_user_prompt(args.topic, target_min, chapters)

    ep, provider = None, "fallback"
    for name, fn in (("groq", try_groq), ("openrouter", try_openrouter), ("gemini", try_gemini)):
        try:
            ep = fn(prompt)
            if ep:
                provider = name
                break
        except Exception as exc:
            print(f"[writer] {name} skipped: {exc}")
    if not ep:
        ep = fallback_episode(args.topic)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    ep["id"] = re.sub(r"[^a-zA-Z0-9_-]+", "_", ep.get("id", "ep")).strip("_")[:32] or "ep"
    ep["writer_provider"], ep["target_minutes"] = provider, target_min
    ep["generated_at"], ep["run_tag"] = datetime.now(timezone.utc).isoformat(), ts
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(ep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"EPISODE_WRITTEN: provider={provider} scenes={len(ep['scenes'])} file={out_path}")


if __name__ == "__main__":
    main()
