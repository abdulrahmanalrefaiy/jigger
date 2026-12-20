#!/usr/bin/env python3
"""Chapter-by-chapter AI Episode Writer for Long-Form True-Story Arabic Documentaries."""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib import request

SYSTEM_PROMPT = (
    "أنت كاتب سيناريو وثائقي عربي ساخر بأسلوب قريب من الدحيح وقنوات القصص الحقيقية. "
    "اكتب بالعربية الفصحى السلسة الممزوجة بلمسات عامية خفيفة وكوميديا سوداء ذكية ومعلومات حقيقية وموثقة 100%. "
    "أعد JSON فقط بدون أي نص خارجه أو markdown."
)

UA = "Mozilla/5.0 (compatible; BarMX-Cinema/2.0)"


def _extract_json(text):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if m:
        text = m.group(1)
    else:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            text = text[start:end + 1]
    return json.loads(text)


def _http_json(url, payload, headers, timeout=120):
    req = request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": UA, **headers},
        method="POST",
    )
    with request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def call_llm(prompt, max_tokens=2200):
    # 1) Groq
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key:
        for model in ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3-32b", "llama-3.3-70b-versatile"):
            try:
                res = _http_json(
                    "https://api.groq.com/openai/v1/chat/completions",
                    {
                        "model": model,
                        "temperature": 0.75,
                        "max_tokens": max_tokens,
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": prompt},
                        ],
                    },
                    {"Authorization": f"Bearer {groq_key}"},
                )
                return _extract_json(res["choices"][0]["message"]["content"]), f"groq:{model}"
            except Exception as e:
                print(f"[writer] groq/{model} failed: {e}")

    # 2) Gemini
    gem_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gem_key:
        for model in ("gemini-3-flash-preview", "gemini-2.5-flash-lite", "gemini-2.5-flash"):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gem_key}"
                res = _http_json(
                    url,
                    {
                        "contents": [{"parts": [{"text": SYSTEM_PROMPT + "\n\n" + prompt}]}],
                        "generationConfig": {"temperature": 0.75, "responseMimeType": "application/json"},
                    },
                    {},
                )
                return _extract_json(res["candidates"][0]["content"]["parts"][0]["text"]), f"gemini:{model}"
            except Exception as e:
                print(f"[writer] gemini/{model} failed: {e}")

    # 3) OpenRouter
    or_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if or_key:
        for model in ("meta-llama/llama-3.3-70b-instruct:free", "google/gemma-3-27b-it:free", "qwen/qwen3-235b-a22b:free", "deepseek/deepseek-r1:free"):
            try:
                res = _http_json(
                    "https://openrouter.ai/api/v1/chat/completions",
                    {
                        "model": model,
                        "temperature": 0.75,
                        "max_tokens": max_tokens,
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": prompt},
                        ],
                    },
                    {"Authorization": f"Bearer {or_key}"},
                )
                return _extract_json(res["choices"][0]["message"]["content"]), f"openrouter:{model}"
            except Exception as e:
                print(f"[writer] openrouter/{model} failed: {e}")

    if groq_key:
        try:
            req = request.Request("https://api.groq.com/openai/v1/models", headers={"Authorization": f"Bearer {groq_key}", "User-Agent": UA})
            with request.urlopen(req, timeout=20) as resp:
                m_list = [m["id"] for m in json.loads(resp.read().decode("utf-8")).get("data", []) if "whisper" not in m["id"] and "guard" not in m["id"] and "tts" not in m["id"]]
            for model in m_list[:5]:
                try:
                    res = _http_json(
                        "https://api.groq.com/openai/v1/chat/completions",
                        {"model": model, "temperature": 0.75, "max_tokens": max_tokens,
                         "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]},
                        {"Authorization": f"Bearer {groq_key}"},
                    )
                    return _extract_json(res["choices"][0]["message"]["content"]), f"groq-auto:{model}"
                except Exception as e:
                    print(f"[writer] groq-auto/{model} failed: {e}")
        except Exception as e:
            print(f"[writer] groq /models lookup failed: {e}")

    raise RuntimeError("All LLM providers failed (check GROQ_API_KEY / GEMINI_API_KEY / OPENROUTER_API_KEY)")


def make_outline(topic, chapters):
    prompt = f"""صمم خطة حلقة وثائقية عربية مبنية على قصص وحقائق تاريخية وعلمية حقيقية وموثقة حول: "{topic}".
قسّم الحلقة إلى {chapters} فصول متسلسلة ومشوقة (الفصل الأول خطاف صادم، والأخير خلاصة عميقة وطريفة).
أعد JSON بهذا الشكل فقط:
{{
  "id": "ep_short_english_slug",
  "title": "عنوان عربي جذاب للحلقة",
  "chapters": [
    {{"num": 1, "heading": "عنوان الفصل", "summary": "ملخص دقيق لما سيُروى في هذا الفصل"}}
  ]
}}"""
    data, prov = call_llm(prompt, max_tokens=1800)
    chs = data.get("chapters") or []
    if len(chs) < 3:
        raise ValueError(f"Outline too short: {len(chs)} chapters")
    return data, prov


def write_chapter(topic, ch_info, total_chapters, words_target):
    prompt = f"""أنت تكتب الفصل {ch_info['num']} من أصل {total_chapters} من حلقة وثائقية حقيقية بعنوان: "{topic}".
عنوان هذا الفصل: {ch_info.get('heading', '')}
ملخص الفصل: {ch_info.get('summary', '')}

اكتب 3 مشاهد سردية غنية ومترابطة بمجموع لا يقل عن {words_target} كلمة سردية تقريباً (أسلوب الدحيح: حقائق موثقة، تفاصيل حقيقية، تشبيهات طريفة، وسخرية سوداء هادئة).
لكل مشهد أعطني visual_keywords (2 إلى 3 كلمات إنجليزية ملموسة تصف فيديو حقيقي من Pexels/Pixabay يطابق كلام المشهد تماماً).

أعد JSON بهذا الشكل فقط:
{{
  "scenes": [
    {{
      "chapter": {ch_info['num']},
      "narration": "نص السرد الصوتي الكامل والمشوق لهذا المشهد...",
      "visual_prompt": "English cinematic documentary scene description",
      "visual_keywords": "two three english words",
      "accent": [210, 145, 70],
      "motion": "zoom_in"
    }}
  ]
}}"""
    data, prov = call_llm(prompt, max_tokens=2600)
    scenes = data.get("scenes") or []
    if not scenes:
        raise ValueError(f"Empty scenes for chapter {ch_info['num']}")
    return scenes, prov


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic", default="أغرب قرارات تاريخية حقيقية غيّرت مسار العالم بالخطأ")
    parser.add_argument("--minutes", type=int, default=15)
    parser.add_argument("--chapters", type=int, default=0)
    parser.add_argument("--out", default="films/data/current_episode.json")
    args = parser.parse_args()

    target_min = max(5, min(45, args.minutes))
    chapters_n = args.chapters if args.chapters > 0 else max(4, min(12, round(target_min / 3)))
    words_per_ch = max(220, int((target_min * 120) / chapters_n))

    print(f"[writer] Target={target_min}m | chapters={chapters_n} | ~{words_per_ch} words/chapter")
    outline, prov = make_outline(args.topic, chapters_n)
    all_scenes = []
    providers = {prov}

    for ch in outline["chapters"][:chapters_n]:
        try:
            scenes, c_prov = write_chapter(outline.get("title", args.topic), ch, chapters_n, words_per_ch)
            all_scenes.extend(scenes)
            providers.add(c_prov)
            w_cnt = sum(len(str(s.get("narration", "")).split()) for s in scenes)
            print(f"[writer] Chapter {ch.get('num')}/{chapters_n}: {len(scenes)} scenes, {w_cnt} words ({c_prov})")
        except Exception as e:
            print(f"[writer] Chapter {ch.get('num')} failed once ({e}), retrying...")
            scenes, c_prov = write_chapter(outline.get("title", args.topic), ch, chapters_n, words_per_ch)
            all_scenes.extend(scenes)
            providers.add(c_prov)

    total_words = sum(len(str(s.get("narration", "")).split()) for s in all_scenes)
    if total_words < 600:
        print(f"[writer] ERROR: generated script too short ({total_words} words)")
        sys.exit(1)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    ep = {
        "id": re.sub(r"[^a-zA-Z0-9_-]+", "_", outline.get("id", "ep")).strip("_")[:32] or "ep",
        "title": outline.get("title", args.topic),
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
    print(f"EPISODE_WRITTEN: provider={ep['writer_provider']} scenes={len(all_scenes)} words={total_words} file={out_path}")


if __name__ == "__main__":
    main()
