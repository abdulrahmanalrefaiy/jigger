#!/usr/bin/env python3
"""V3 Episode Writer: Hook+Intro, real stories, light comedy, Arabic proofread, literal shot_query & pop-up callouts."""
import argparse
import json
import time
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib import request

SYSTEM_PROMPT = (
    "أنت كاتب ومدقق سيناريو وثائقي عربي محترف بأسلوب مشوّق قريب من الدحيح مع كوميديا خفيفة ذكية. "
    "قواعد صارمة: "
    "1) اكتب عربية فصحى سلسة وسليمة 100% خالية من الأخطاء الإملائية والنحوية. "
    "2) اكتب جميع الأرقام والسنوات بالحروف العربية (مثل: ألف وتسعمئة وتسعين، ثلاثمئة، خمس ثوانٍ) حتى يكون نطق الصوت الآلي مثالياً. "
    "3) شكّل الكلمات الصعبة أو الملتبسة فقط بالتشكيل الصحيح. "
    "4) أعد JSON فقط بدون أي نص خارجه."
)
try:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    from growth_intel import safe_growth_prompt
    SYSTEM_PROMPT += safe_growth_prompt("athar")
except Exception:
    pass

UA = "Mozilla/5.0 (compatible; BarMX-Cinema/3.0)"


def _extract_json(text):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if m:
        text = m.group(1)
    else:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            text = text[start:end + 1]
    text = re.sub(r",\s*([}\]])", r"\1", text)
    return json.loads(text, strict=False)


def _http_json(url, payload, headers, timeout=120):
    req = request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": UA, **headers},
        method="POST",
    )
    with request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def call_llm(prompt, max_tokens=2400):
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key:
        for model in ("openai/gpt-oss-120b", "openai/gpt-oss-20b"):
            for attempt in range(4):
                try:
                    payload = {
                        "model": model,
                        "temperature": 0.6,
                        "max_tokens": max_tokens,
                        "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}],
                    }
                    if model == "openai/gpt-oss-120b":
                        payload["response_format"] = {"type": "json_object"}
                    res = _http_json(
                        "https://api.groq.com/openai/v1/chat/completions",
                        payload,
                        {"Authorization": f"Bearer {groq_key}"},
                    )
                    return _extract_json(res["choices"][0]["message"]["content"]), f"groq:{model}"
                except Exception as e:
                    msg = str(e)
                    print(f"[writer] groq/{model} try {attempt + 1}/4 failed: {msg}")
                    if "429" in msg and attempt < 3:
                        wait_s = 20 * (attempt + 1)
                        print(f"[writer] rate-limited, sleeping {wait_s}s...")
                        time.sleep(wait_s)
                        continue
                    break

    gem_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gem_key:
        for model in ("gemini-2.5-flash-lite", "gemini-2.5-flash"):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gem_key}"
                res = _http_json(
                    url,
                    {"contents": [{"parts": [{"text": SYSTEM_PROMPT + "\n\n" + prompt}]}],
                     "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"}},
                    {},
                )
                return _extract_json(res["candidates"][0]["content"]["parts"][0]["text"]), f"gemini:{model}"
            except Exception as e:
                print(f"[writer] gemini/{model} failed: {e}")

    or_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if or_key:
        for model in ("meta-llama/llama-3.3-70b-instruct:free", "google/gemma-3-27b-it:free", "qwen/qwen3-235b-a22b:free"):
            try:
                res = _http_json(
                    "https://openrouter.ai/api/v1/chat/completions",
                    {"model": model, "temperature": 0.6, "max_tokens": max_tokens, "response_format": {"type": "json_object"},
                     "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]},
                    {"Authorization": f"Bearer {or_key}"},
                )
                return _extract_json(res["choices"][0]["message"]["content"]), f"openrouter:{model}"
            except Exception as e:
                print(f"[writer] openrouter/{model} failed: {e}")

    raise RuntimeError("All LLM providers failed")


def pick_trending_topic(cli_topic: str) -> str:
    if cli_topic and cli_topic.strip():
        return cli_topic.strip()
    q_path = Path("data/content_queue.json")
    if q_path.exists():
        try:
            d = json.loads(q_path.read_text(encoding="utf-8"))
            for it in d.get("items", []):
                if it.get("channel") == "athar" and it.get("source") == "google_trends" and it.get("title"):
                    return str(it["title"]).strip()
        except Exception:
            pass
    return "ماذا لو توقفت الأرض عن الدوران فجأة ليوم واحد؟"


def make_outline(topic, chapters):
    prompt = f"""صمّم خطة حلقة وثائقية عربية مشوقة مبنية على حقائق علمية أو تاريخية حقيقية وموثقة حول: "{topic}".
الهيكل الإلزامي:
- الفصل 1: خطاف صادم وطريف + مقدمة تشرح بوضوح للمشاهد ماذا سيكتشف في هذه الحلقة ولماذا ستغير نظرته.
- الفصول الوسطى: قلب القصة، أمثلة واقعية، شخصيات حقيقية مع لمسة كوميديا خفيفة ذكية.
- الفصل الأخير: الخلاصة المدهشة وسؤال ذكي يترك المشاهد يفكر.
قسّمها إلى {chapters} فصول. أعد JSON فقط:
{{
  "id": "ep_short_english_slug",
  "title": "عنوان عربي جذاب للحلقة",
  "chapters": [
    {{"num": 1, "heading": "عنوان الفصل", "summary": "ملخص واضح للفصل"}}
  ]
}}"""
    data, prov = call_llm(prompt, max_tokens=3000)
    if len(data.get("chapters") or []) < 2:
        raise ValueError("Outline too short")
    return data, prov


def write_chapter(title, ch_info, total_chapters, words_target):
    prompt = f"""أنت تكتب الفصل {ch_info['num']} من {total_chapters} لحلقة: "{title}".
عنوان الفصل: {ch_info.get('heading', '')}
ملخص الفصل: {ch_info.get('summary', '')}

اكتب 3 مشاهد متماسكة بمجموع ~{words_target} كلمة سردية.
شروط دقيقة لكل مشهد:
- `narration`: عربية فصحى سلسة، أرقام مكتوبة بالحروف العربية، بدون رموز أو إيموجي، مع كوميديا خفيفة ومعلومات حقيقية.
- `shot_query`: 2 إلى 3 كلمات إنجليزية ملموسة وقابلة للتصوير الفعلي في Pixabay وتطابق هذا المشهد حرفياً (مثل: "planet earth space" أو "ocean tsunami wave" أو "scientist lab microscope" أو "vintage clock ticking"). لا تكتب كلمات مجردة أو فلسفية!
- `callout_title`: عنوان قصير جداً لنافذة منبثقة جميلة (مثلاً: "حقيقة علمية" أو "معلومة سريعة" أو "شخصية القصة") — اتركها فارغة إذا لا يلزم.
- `callout_text`: جملة قصيرة مدهشة (5 إلى 11 كلمة) تظهر داخل النافذة المنبثقة فوق الفيديو.

أعد JSON فقط:
{{
  "scenes": [
    {{
      "chapter": {ch_info['num']},
      "narration": "نص السرد الصوتي...",
      "shot_query": "two three concrete english nouns",
      "callout_title": "حقيقة علمية",
      "callout_text": "معلومة قصيرة ومدهشة من المشهد",
      "accent": [245, 158, 11]
    }}
  ]
}}"""
    data, prov = call_llm(prompt, max_tokens=2600)
    scenes = data.get("scenes") or []
    if not scenes:
        raise ValueError(f"Empty scenes ch {ch_info['num']}")
    return scenes, prov


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="")
    ap.add_argument("--minutes", type=int, default=15)
    ap.add_argument("--chapters", type=int, default=0)
    ap.add_argument("--out", default="films/data/current_episode.json")
    args = ap.parse_args()

    topic = pick_trending_topic(args.topic)
    target_min = max(4, min(65, args.minutes))
    chapters_n = args.chapters if args.chapters > 0 else max(3, min(20, round(target_min / 4)))
    words_per_ch = max(180, int((target_min * 130) / chapters_n))

    print(f"[writer] Topic={topic} | Target={target_min}m | chapters={chapters_n} | ~{words_per_ch} w/ch")
    outline, prov = make_outline(topic, chapters_n)
    all_scenes = []
    providers = {prov}

    for ch in outline["chapters"][:chapters_n]:
        try:
            scenes, c_prov = write_chapter(outline.get("title", topic), ch, chapters_n, words_per_ch)
        except Exception as e:
            print(f"[writer] Chapter {ch.get('num')} retry: {e}")
            scenes, c_prov = write_chapter(outline.get("title", topic), ch, chapters_n, words_per_ch)
        all_scenes.extend(scenes)
        providers.add(c_prov)
        time.sleep(15)

    total_words = sum(len(str(s.get("narration", "")).split()) for s in all_scenes)
    if total_words < 350:
        print(f"[writer] ERROR: script too short ({total_words} words)")
        sys.exit(1)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    ep = {
        "id": re.sub(r"[^a-zA-Z0-9_-]+", "_", outline.get("id", "ep")).strip("_")[:32] or "ep",
        "title": outline.get("title", topic),
        "genre": "science_history_dark_comedy",
        "language": "ar",
        "writer_provider": ",".join(sorted(providers)),
        "target_minutes": target_min,
        "total_words": total_words,
        "scenes": all_scenes,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "run_tag": ts,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(ep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"EPISODE_WRITTEN: provider={ep['writer_provider']} scenes={len(all_scenes)} words={total_words}")


if __name__ == "__main__":
    main()
