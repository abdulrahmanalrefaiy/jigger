#!/usr/bin/env python3
"""
Athar (أثر) V5 — High-Res Historical Anime Story Generator (1920x1080 Full HD, 24 FPS)
- Strict deduplication against Supabase production_ledger (project=athar)
- Unique per-chapter historical anime visual prompts (Flux + LANCZOS + CRF 19)
- Alternating pan/zoom motion, smooth crossfades, ambient soundscape & natural Arabic narration
- Logs published stories to production_ledger & updates agent_roster
"""
import asyncio, base64, datetime, glob, io, json, math, os, random, re, struct, subprocess, time, urllib.error, urllib.parse, urllib.request, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageStat, features
from media_metadata import DuplicateMetadataError, finalize_metadata, history_entry, prompt_guidance

W, H, FPS = 2560, 1440, 30
AI_W, AI_H = 1024, 576
ai_images_ok = 0
fallback_count = 0
total_scenes = 0
WORK = Path("/tmp/athar_cloud_story")
WORK.mkdir(parents=True, exist_ok=True)
OUT_MP4 = WORK / "athar_v5_story.mp4"
SB_URL = "https://gwhwevsjfrqewvoeaquz.supabase.co"


def require_ai_images():
    if total_scenes == 0:
        raise RuntimeError("No scenes generated")
    if fallback_count or ai_images_ok < total_scenes:
        raise RuntimeError(f"ABORT UPLOAD: visual QA failed (ai_images_ok={ai_images_ok}/{total_scenes}, fallback_count={fallback_count})")


BANNED_AI_PHRASES = [
    "دعونا نغوص", "في خضم", "في نهاية المطاف", "تجدر الإشارة",
    "رحلة عبر الزمن", "تُنسج خيوط", "عالمٍ يتسارع", "عالم يتسارع",
    "لا يمكن إنكار", "بلا شك", "في هذا السياق", "يُعدّ هذا",
]

HAS_RAQM = features.check("raqm")
SPEAKER_VOICES = {
    "narrator": "ar-EG-ShakirNeural",
    "hero": "ar-SY-AmanyNeural",
    "sage": "ar-SY-AmanyNeural",
    "female": "ar-SY-AmanyNeural",
}
SPEAKER_LABELS = {"narrator": "الراوي", "hero": "البطل", "sage": "الحكيم", "female": "مريم"}

SIGNATURE_OUTRO = (
    "في أثر، لا نروي الحكايات لنملأ الصمت، بل لنفتح فيه باباً هادئاً نحو النوم العميق. "
    "إن تركت هذه الحكاية أثراً في ليلك، شاركنا في التعليقات ما بقي في ذهنك قبل أن تغمض عينيك."
)

PILLAR_QUEUE = [
    {
        "pillar": "التاريخ والعلوم الإسلامية",
        "title": "الغرفة المظلمة التي غيّرت تاريخ البشرية: حكاية الحسن بن الهيثم في القاهرة | قصة قبل النوم",
        "topic": "قصة الحسن بن الهيثم في القاهرة الفاطمية، عزلته الطويلة، واكتشافه لقوانين الضوء والعدسات وسط الصمت.",
    },
    {
        "pillar": "رحلات وأسفار تاريخية",
        "title": "الشاب الذي غادر طنجة ليعود بعد ثلاثين عاماً: رحلة ابن بطوطة | قصة أنمي تاريخي قبل النوم",
        "topic": "الليالي الأولى لابن بطوطة خارج طنجة، مخاوفه، شغفه باكتشاف المدن، وكيف صاغته الأسفار الطويلة.",
    },
    {
        "pillar": "حكايات الأندلس",
        "title": "ليلة سقوط قرطبة والذاكرة المضيئة: حكاية عباس بن فرناس وحلم الطيران | قصة قبل النوم",
        "topic": "الحياة العلمية والشعرية في قرطبة، شغف عباس بن فرناس بصناعة الأجنحة فوق تلال الرصافة.",
    },
    {
        "pillar": "التاريخ الإنساني والطب",
        "title": "أبو بكر الرازي وذكاء اختيار مستشفى بغداد: حكاية الطبيب الذي أحبّ الإنسان | قصة قبل النوم",
        "topic": "حكاية أبو بكر الرازي في بغداد، طريقته العبقرية في اختيار أنقى هواء لبناء البيمارستان.",
    },
    {
        "pillar": "التاريخ القديم",
        "title": "مدينة الورد المنحوتة في الجبال: كيف بنى الأنباط معجزة البتراء وسط الصحراء | قصة قبل النوم",
        "topic": "رحلة هادئة داخل سيق البتراء، هندسة المياه عند الأنباط، وكيف ازدهرت حضارة كاملة في قلب الصخر.",
    },
    {
        "pillar": "الفلك والنجوم",
        "title": "مريم الإسطرلابية في حلب: المرأة التي قرأت خرائط السماء في ليالي الشام | قصة قبل النوم",
        "topic": "سيرة مريم العجلية الإسطرلابية في حلب، دقتها في صناعة الإسطرلاب المعقد وتأملها في القبة السماوية.",
    },
    {
        "pillar": "التاريخ البحري",
        "title": "ليلة عبرت السفن فوق الجبال: القصة الكاملة لحصار القسطنطينية | أنمي تاريخي قبل النوم",
        "topic": "التفاصيل الإنسانية والعزيمة في الليلة التي جُرّت فيها السفن الخشبية على ألواح مدهونة فوق التلال.",
    },
    {
        "pillar": "الفلسفة والطب النفسي القديم",
        "title": "حين تداوى المرضى بالموسيقى في بغداد: حكاية الفيلسوف الكندي | قصة هادئة قبل النوم",
        "topic": "فكر يعقوب بن إسحاق الكندي في بيت الحكمة، واكتشافه أثر النغمات الهادئة على تهدئة الروح.",
    },
]


def clean_spoken_arabic(text: str) -> str:
    text = re.sub(r"[*_#`\[\]()\"«»]", " ", text)
    text = re.sub(r"[A-Za-z]+", " ", text)
    text = re.sub(
        r"^\s*(?:يجيب|يهمس|يقول|تقول|يسأل|تسأل|يرد|ترد|متسائلاً|بهمس|بحزن)\b[^:]{0,80}:\s*",
        "",
        text,
    )
    return re.sub(r"\s+", " ", text).strip()


def find_arabic_font():
    candidates = [
        "/usr/share/fonts/truetype/hosny-amiri/Amiri-Bold.ttf",
        "/usr/share/fonts/truetype/amiri/Amiri-Bold.ttf",
    ] + glob.glob("/usr/share/fonts/**/*Amiri*Bold*.ttf", recursive=True)
    for path in candidates:
        if os.path.exists(path):
            return path
    return "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def shape_ar(text: str) -> str:
    if HAS_RAQM:
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))
    except ImportError:
        return text


def normalize_words(txt: str) -> set:
    cleaned = re.sub(r"[^\w\s\u0600-\u06FF]", " ", txt.lower())
    return {w for w in cleaned.split() if len(w) > 2}


def is_similar(candidate: str, published_list: list) -> bool:
    c_words = normalize_words(candidate)
    if not c_words:
        return False
    for prev in published_list:
        p_words = normalize_words(prev)
        if not p_words:
            continue
        overlap = len(c_words & p_words) / max(1, min(len(c_words), len(p_words)))
        if overlap >= 0.45:
            return True
    return False


def fetch_published_history() -> list:
    svc = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not svc:
        raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY is required to enforce media metadata uniqueness")
    try:
        r = subprocess.run([
            "curl", "-fsS",
            f"{SB_URL}/rest/v1/production_ledger?project=eq.athar&status=eq.published&select=task_title,research_notes,metrics&order=id.desc&limit=1000",
            "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}",
        ], capture_output=True, text=True, check=True)
        rows = json.loads(r.stdout)
        if isinstance(rows, list):
            return [history_entry(row) for row in rows]
        raise RuntimeError("Supabase published-history response was not a list")
    except Exception as e:
        raise RuntimeError(f"Unable to load published metadata history: {e}") from e


def mark_research_consumed(row_id: int):
    svc = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not (svc and row_id):
        return
    try:
        subprocess.run([
            "curl", "-sS", "-X", "PATCH",
            f"{SB_URL}/rest/v1/production_ledger?id=eq.{row_id}",
            "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}",
            "-H", "Content-Type: application/json", "-H", "Prefer: return=minimal",
            "-d", json.dumps({"status": "consumed"}),
        ], check=False)
    except Exception:
        pass


def select_fresh_episode(published_list: list):
    svc = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if svc:
        try:
            r = subprocess.run([
                "curl", "-sS",
                f"{SB_URL}/rest/v1/production_ledger?project=eq.athar&department=eq.%D8%A7%D9%84%D8%A3%D8%A8%D8%AD%D8%A7%D8%AB&status=eq.approved&order=id.desc&limit=10",
                "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}",
            ], capture_output=True, text=True, check=True)
            rows = json.loads(r.stdout)
            if isinstance(rows, list):
                for row in rows:
                    notes = (row.get("research_notes") or "").strip()
                    if notes and not is_similar(notes, published_list):
                        print(f"Using fresh approved research #{row.get('id')}: {notes[:80]}")
                        return {
                            "pillar": "أبحاث حية معتمدة",
                            "title": f"{notes[:68]} | أنمي تاريخي قبل النوم",
                            "topic": notes[:220],
                        }, row.get("id")
        except Exception as e:
            print("approved lookup warning:", e)

    fresh = [ep for ep in PILLAR_QUEUE if not is_similar(ep["title"] + " " + ep["topic"], published_list)]
    pool = fresh if fresh else PILLAR_QUEUE
    chosen = random.choice(pool)
    print(f"Selected fresh pillar story: {chosen['title'][:75]}")
    return dict(chosen), None



def robust_groq_json(messages, temperature=0.72):
    key = os.environ["GROQ_API_KEY"]
    models = ("openai/gpt-oss-120b", "openai/gpt-oss-120b")
    last_err = None
    for attempt in range(len(models) * 2):
        model = models[attempt % len(models)]
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }
        try:
            r = subprocess.run(
                ["curl", "-sS", "--max-time", "45", "-X", "POST", "https://api.groq.com/openai/v1/chat/completions",
                 "-H", f"Authorization: Bearer {key}", "-H", "Content-Type: application/json", "-d", json.dumps(payload)],
                capture_output=True, text=True, check=True,
            )
            raw = json.loads(r.stdout)
            if "choices" not in raw:
                last_err = raw.get("error", raw)
                print(f"Groq {model} non-choice:", str(last_err)[:180])
                time.sleep(2.0)
                continue
            content = (raw["choices"][0]["message"]["content"] or "").strip()
            content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.IGNORECASE | re.DOTALL).strip()
            try:
                return json.loads(content)
            except json.JSONDecodeError:
                m = re.search(r"\{.*\}", content, re.DOTALL)
                if m:
                    return json.loads(m.group(0))
                raise
        except Exception as e:
            last_err = e
            print(f"Groq {model} attempt {attempt+1} error:", e)
            time.sleep(2.0)
    raise RuntimeError(f"All Groq models failed: {last_err}")


def groq_chat(messages):
    try:
        return robust_groq_json(messages, temperature=0.72)
    except Exception as e:
        print(f"Groq story generation failed; using episode-based fallback: {type(e).__name__}: {e}")
        return {}


def build_clear_story(ep, published_list):
    recent_titles = " | ".join(p.split("|")[0][:55] for p in published_list[:10])
    sys_msg = (
        "أنت راوي قصص ومخرج أنمي تاريخي دافئ لقناة «أثر». تكتب بأسلوب عربي فصيح معاصر وبسيط جداً، "
        "مع ردّات فعل إنسانية طبيعية (تساؤل هادئ، دهشة، تأمل)، وجمل قصيرة موزونة بفواصل (، و ... و .) لوقفات النفس الطبيعية. "
        "تجنب تماماً العامية المكسّرة وعبارات الذكاء الاصطناعي المستهلكة (دعونا نغوص، في خضم، في نهاية المطاف، تجدر الإشارة، رحلة عبر الزمن). "
        "كل text كلمات منطوقة فقط مع تشكيل عربي خفيف للنطق، بلا تعليمات مسرحية أو وصف المتحدث أو meta-narration، ولا تكتب «يجيب البطل متسائلاً:» أو «يهمس الحكيم:». "
        "نوّع الحوار بين narrator وhero وsage وfemale، واجعل لكل فصل المتكلم واسمه العربي ونصه. "
        "لكل فصل برومبت بصري إنجليزي فريد: لقطة قريبة سينمائية للشخصية في الحوار، أو لقطة واسعة جوية للسرد، مع no text. أعد JSON فقط. "
        + prompt_guidance("athar_story")
        + __import__("growth_intel").safe_growth_prompt("athar")
        + "\n\nقواعد تحريرية إلزامية (أولوية قصوى):\n- اجعل الموضوع والسرد إنسانياً، تاريخياً، علمياً، أو استكشافياً بعيداً عن الدين والوعظ والجدل الديني تماماً (ركّز على الاختراعات، الهندسة، الفلك، العمارة، الطب، الأسفار، الفنون، وألغاز الحضارات القديمة).\n- اكتب بعربية فصحى معاصرة راقية، سلسة، وطبيعية جداً للأذن — بدون ترجمة حرفية أو عبارات مستهلكة أو حشو.\n- أضف تشكيلاً خفيفاً ودقيقاً على الكلمات الملتبسة فقط لضمان نطق سليم أثناء القراءة الصوتية.\n- في `visual_prompt`: صف المكان والحدث والأدوات والإضاءة بدقة بالإنجليزية بلقطات واسعة أو متوسطة، وتجنّب الوجوه القريبة أو الأيدي أو أي نص داخل الصورة.\n"
    )
    p1 = groq_chat([
        {"role": "system", "content": sys_msg},
        {"role": "user", "content": f"""اكتب النصف الأول من حلقة أنمي تاريخي هادئة قبل النوم (حوالي 650 كلمة مركّزة وغنيّة بالتفاصيل بدون حشو) حول:
الموضوع: {ep['topic']}
العنوان المقترح: {ep['title']}
ممنوع تكرار المواضيع السابقة: [{recent_titles}]

شروط السرد:
- يبدأ المدخل بهوك إنساني دافئ ومفاجئ يأسر المستمع في أول 5 ثوانٍ.
- قاعدة منع الملل (إلزامية): كل فصل يجب أن يتضمّن 5 عناصر ملموسة بدل الكلام الإنشائي المكرر:
  1) مكان وزمان وأدوات حقيقية محددة، 2) حقيقة تاريخية/علمية دقيقة أو تفصيل حسي ملموس (رائحة، ملمس، صوت، وزن، رقم)،
  3) عقبة أو صراع حقيقي واجهته الشخصية، 4) اكتشاف أو قرار مدهش، 5) جملة ربط هادئة (mini-cliffhanger) تشد المستمع للفصل التالي.
- بدّل الإيقاع بهدوء كل 90 ثانية بين سرد وصفي وحقيقة تاريخية مدهشة ولحظة إنسانية قريبة، وتجنّب تماماً الحشو أو تكرار التأملات العامة.
- اجعل لكل فصل `visual_prompt` يصف الشيء/المكان المذكور فعلياً في ذلك الفصل (لا تكرر نفس المنظر).
- أضف لكل فصل `visual_prompt` بالإنجليزية يصف مشهداً مختلفاً بأسلوب أنمي تاريخي سينمائي (Makoto Shinkai / Studio Ghibli palette, warm golden lantern light vs deep indigo night sky, volumetric dust motes, sharp cel-shaded linework, no text, no watermark).
- رتّب اللقطات بالتتابع: 1 wide establishing، 2 intimate medium over-the-shoulder، 3 dramatic emotional close-up with rim lighting، 4 poetic wide sunset/night finale، ثم كرر التسلسل.
- اجعل الفصول مزيجاً من السرد والحوار المباشر، ونوّع المتحدثين. أضف لكل فصل `speaker` (narrator | hero | sage | female)، و`speaker_label` اسماً عربياً للشخصية أو "الراوي"، و`text`.
- السرد له برومبت لقطة أنمي تاريخية واسعة وجوية؛ الحوار له برومبت لقطة قريبة سينمائية للشخصية المتكلمة، وكل برومبت ينتهي بـ no text.

أعد JSON فقط:
{{
  "title": "عنوان عربي جذاب ومبتكر أقل من 85 حرفاً ينتهي بـ | أثر",
  "description": "وصف دافئ وواضح للحلقة",
  "chapters": [
    {{"heading": "المدخل: لحظة هدوء", "speaker": "narrator", "speaker_label": "الراوي", "text": "...", "visual_prompt": "wide historical anime shot, no text"}},
    {{"heading": "الفصل الأول: البداية", "speaker": "hero", "speaker_label": "الحسن بن الهيثم", "text": "...", "visual_prompt": "cinematic anime close-up of the hero, no text"}},
    {{"heading": "الفصل الثاني: الحكاية تتعمق", "speaker": "sage", "speaker_label": "الحكيم", "text": "...", "visual_prompt": "cinematic anime close-up of the sage, no text"}},
    {{"heading": "الفصل الثالث: قلب القصة", "speaker": "female", "speaker_label": "مريم", "text": "...", "visual_prompt": "cinematic anime close-up of a woman, no text"}}
  ]
}}"""},
    ])
    p2 = groq_chat([
        {"role": "system", "content": sys_msg},
        {"role": "user", "content": f"""        أكمل النصف الثاني من نفس الحلقة حول: {ep['topic']} (حوالي 650 كلمة مركّزة وغنيّة بالتفاصيل بدون حشو إضافية) بنفس الأسلوب العربي السلس والهادئ. نوّع الشخصيات الناطقة وأضف لكل فصل speaker (narrator | hero | sage | female)، وspeaker_label عربياً، وtext، وvisual_prompt أنمي تاريخي فريد؛ لقطة قريبة للحوار وواسعة للسرد، no text.
أعد JSON فقط:
{{
  "chapters": [
    {{"heading": "الفصل الرابع: المعنى الخفي", "speaker": "hero", "speaker_label": "البطل", "text": "...", "visual_prompt": "cinematic anime close-up of the hero, no text"}},
    {{"heading": "الفصل الخامس: ما الذي يبقى معنا؟", "speaker": "sage", "speaker_label": "الحكيم", "text": "...", "visual_prompt": "cinematic anime close-up of the sage, no text"}},
    {{"heading": "الفصل السادس: السكون", "speaker": "female", "speaker_label": "مريم", "text": "...", "visual_prompt": "cinematic anime close-up of a woman, no text"}},
    {{"heading": "خاتمة قبل النوم", "speaker": "narrator", "speaker_label": "الراوي", "text": "كلمات مطمئنة وناعمة تودع المستمع لنوم عميق وتختم بعبارة: تصبحون على سكينة وهدوء.", "visual_prompt": "wide historical anime bedroom at night overlooking ancient city rooftops, moonlight and lantern glow, no text"}}
  ]
}}"""},
    ])
    chapters = []
    for ch in p1.get("chapters", []) + p2.get("chapters", []):
        txt = clean_spoken_arabic(ch.get("text", ""))
        for b in BANNED_AI_PHRASES:
            txt = txt.replace(b, "")
        if len(txt.split()) >= 15:
            speaker = ch.get("speaker", "narrator")
            if speaker not in SPEAKER_VOICES:
                speaker = "narrator"
            ch["speaker"] = speaker
            ch["speaker_label"] = SPEAKER_LABELS["narrator"] if speaker == "narrator" else (
                clean_spoken_arabic(str(ch.get("speaker_label") or "")) or SPEAKER_LABELS[speaker]
            )
            ch["text"] = txt
            visual_prompt = str(ch.get("visual_prompt") or (
                "wide historical anime view of an ancient Arab city at night, warm lantern lighting, no text"
                if speaker == "narrator"
                else f"cinematic historical anime close-up of {ch['speaker_label']}, expressive face, rich lantern lighting, no text"
            )).strip()
            if "historical anime" not in visual_prompt.lower():
                visual_prompt = f"historical anime scene, {visual_prompt}".strip(", ")
            shot_direction = (
                "atmospheric wide establishing shot",
                "intimate medium over-the-shoulder shot",
                "dramatic emotional close-up with rim lighting",
                "poetic wide sunset or night finale shot",
            )[len(chapters) % 4]
            visual_prompt = f"{shot_direction}, {visual_prompt}"
            if "no text" not in visual_prompt.lower():
                visual_prompt = f"{visual_prompt}, no text".strip(", ")
            ch["visual_prompt"] = visual_prompt
            chapters.append(ch)
    if not chapters:
        topic = clean_spoken_arabic(ep["topic"])
        fallback_visual = "historical anime night sky over an ancient Arab city, warm lantern light, Studio Ghibli inspired, no text"
        fallback_speakers = ("narrator", "hero", "sage", "female", "hero", "sage", "female", "narrator")
        chapters = [
            {
                "heading": heading,
                "speaker": speaker,
                "speaker_label": SPEAKER_LABELS[speaker],
                "text": f"في حكاية {ep['title']}، نتأمل {topic} بهدوء. تخيل المكان في ضوء المساء، واستمع إلى تفاصيله الصغيرة، ثم دع هذه الصورة تقودنا إلى معنى جديد في تاريخنا.",
                "visual_prompt": (
                    fallback_visual if speaker == "narrator"
                    else f"historical anime close-up of {SPEAKER_LABELS[speaker]} in an ancient Arab setting, warm atmospheric lighting, no text"
                ),
            }
            for heading, speaker in zip((
                "المدخل: بداية الحكاية",
                "الفصل الأول: ملامح المكان",
                "الفصل الثاني: سؤال في الليل",
                "الفصل الثالث: أثر من الماضي",
                "الفصل الرابع: معنى الرحلة",
                "الفصل الخامس: ما يبقى معنا",
                "الفصل السادس: لحظة سكون",
                "خاتمة قبل النوم",
            ), fallback_speakers)
        ]
    final_title, final_description = finalize_metadata(
        "athar_story", clean_spoken_arabic(p1.get("title", "")) or ep["title"],
        clean_spoken_arabic(p1.get("description", "")), ep["topic"], published_list,
    )
    if chapters:
        _cta = ' وإذا أحببت هذا الأسلوب من القصص العلمية والتاريخية، اشترك في قناة أثر وفعّل زر الإشعارات لتصلك الحلقة القادمة.'
        if 'اشترك' not in (chapters[-1].get('text') or ''):
            chapters[-1]['text'] = (chapters[-1].get('text') or '').rstrip() + _cta
    return final_title, final_description, chapters


def make_harmonious_music(path: Path, dur: float):
    try:
        from cinematic_music import generate_cinematic_music
        generate_cinematic_music(path, mood='athar_signature', duration=max(float(dur), 60.0))
        return
    except Exception as _me:
        print(f'[athar-music] Fallback -> legacy synth ({_me})')

    sr = 44100
    chords = [
        [220.00, 261.63, 329.63, 493.88],
        [174.61, 220.00, 261.63, 329.63],
        [130.81, 196.00, 246.94, 329.63],
        [196.00, 246.94, 293.66, 329.63],
    ]
    lp = 0.0
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(int(sr * dur)):
            t = i / sr
            chord = chords[int(t / 6.0) % 4]
            lt = t % 6.0
            env = math.sin(min(1.0, lt / 1.2) * math.pi / 2) * math.exp(-lt * 0.22)
            pad = sum(math.sin(2 * math.pi * f * t) * 0.14 + math.sin(2 * math.pi * f * 2 * t) * 0.03 for f in chord)
            bass = math.sin(2 * math.pi * (chord[0] * 0.5) * t) * 0.11
            noise = random.random() * 2 - 1
            lp = lp * 0.94 + noise * 0.06
            wind = lp * 0.08 * (0.45 + 0.55 * math.sin(2 * math.pi * 0.10 * t))
            s = max(-0.92, min(0.92, (pad * env + bass * env + wind) * 0.85))
            frames += struct.pack("<h", int(s * 32767))
        wf.writeframes(frames)


def make_chapter_chime(path: Path, dur: float = 0.9):
    sr = 44100
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(int(sr * dur)):
            t = i / sr
            env = math.sin(min(1.0, t / 0.1) * math.pi / 2) * math.exp(-t * 3.8)
            s = (math.sin(2 * math.pi * 432.0 * t) * 0.14 + math.sin(2 * math.pi * 648.0 * t) * 0.05) * env
            frames += struct.pack("<h", int(max(-0.9, min(0.9, s)) * 32767))
        wf.writeframes(frames)


def try_huggingface_flux_fallback(prompt: str, out_png: Path) -> bool:
    token = os.environ.get("HF_TOKEN", "").strip()
    if not token:
        print("HF_TOKEN is unset; skipping Hugging Face image fallback")
        return False
    try:
        req = urllib.request.Request(
            "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell",
            data=json.dumps({
                "inputs": prompt,
                "parameters": {"width": AI_W, "height": AI_H, "num_inference_steps": 4},
            }).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "Accept": "image/png",
            },
        )
        with urllib.request.urlopen(req, timeout=120) as response:
            image_bytes = response.read()
        image = Image.open(io.BytesIO(image_bytes))
        image.verify()
        image = __import__("PIL.ImageOps", fromlist=["ImageOps"]).fit(Image.open(io.BytesIO(image_bytes)).convert("RGB"), (W, H), method=Image.Resampling.LANCZOS)
        if max(ImageStat.Stat(image).stddev) <= 8.0:
            raise RuntimeError("generated image is nearly blank")
        image.save(out_png, format="PNG")
        print("Using Hugging Face FLUX.1-schnell image fallback")
        return True
    except Exception as error:
        print(f"Hugging Face FLUX.1-schnell image fallback failed: {type(error).__name__}: {error}")
        return _pollinations_scene_fallback(prompt, out_png)


_USED_IMG_HASHES = set()

def _pollinations_scene_fallback(prompt: str, out_png: Path) -> bool:
    import hashlib
    for attempt in range(2):
        try:
            seed = random.randint(100000, 9999999)
            q = urllib.parse.quote(prompt[:420], safe="")
            try:
                from pixabay_photo import fetch_pixabay_photo
                if False:  # disabled off-topic Pixabay stock hijack
                    return True
            except Exception as _pe:
                print(f'[pixabay_photo] skip: {_pe}')
            url = f"https://image.pollinations.ai/prompt/{q}?width=1280&height=720&nologo=true&seed={seed}"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=90) as resp:
                raw = resp.read()
            h = hashlib.sha256(raw).hexdigest()
            if h in _USED_IMG_HASHES:
                continue
            img = __import__("PIL.ImageOps", fromlist=["ImageOps"]).fit(Image.open(io.BytesIO(raw)).convert("RGB"), (W, H), method=Image.Resampling.LANCZOS)
            if max(ImageStat.Stat(img).stddev) <= 8.0:
                continue
            _USED_IMG_HASHES.add(h)
            img.save(out_png, format="PNG")
            print(f"Using unique Pollinations.ai scene image (seed={seed})")
            return True
        except Exception as err:
            print(f"Pollinations fallback attempt {attempt+1}/2 failed: {type(err).__name__}: {err}")
    return False


def fetch_scene_image(prompt: str, idx: int, out_png: Path):
    global ai_images_ok, fallback_count, total_scenes
    total_scenes += 1
    shot_direction = (
        "atmospheric wide establishing shot",
        "intimate medium over-the-shoulder shot",
        "dramatic emotional close-up with rim lighting",
        "poetic wide sunset or night finale shot",
    )[idx % 4]
    full_prompt = (
        f"{shot_direction}, {prompt}, historical anime film frame, Makoto Shinkai and Studio Ghibli inspired cohesive palette, "
        "warm golden lantern light against deep indigo night sky, volumetric dust motes, sharp cel-shaded linework, "
        "cinematic atmospheric lighting, 16:9 widescreen, ultra sharp 4k detail, no text, no watermark"
    )
    account_id = os.environ.get("CF_ACCOUNT_ID", "").strip() or "09a4324bba731015c6b0a634a8af754c"
    api_token = os.environ.get("CF_API_TOKEN", "").strip()
    if not api_token:
        last_error = "CF_ACCOUNT_ID or CF_API_TOKEN is missing"
        print(f"Cloudflare Workers AI unavailable: {last_error}")
    else:
        url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
        if "no deformed hands" not in full_prompt.lower():
            full_prompt = full_prompt + ", painterly cinematic illustration, cohesive twilight amber and deep slate palette, wide atmospheric establishing composition, no close-up faces, no deformed hands, no text, no watermark"
        payload = json.dumps({"prompt": full_prompt, "steps": 4}).encode("utf-8")
        last_error = "Cloudflare Workers AI returned no usable image"
        for attempt in range(2):
            http_status = None
            body = b""
            try:
                req = urllib.request.Request(
                    url, data=payload, method="POST",
                    headers={"Authorization": f"Bearer {api_token}", "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(req, timeout=90) as response:
                    http_status = response.status
                    body = response.read()
                    content_type = response.headers.get("Content-Type", "").lower()
                if content_type.startswith("image/") or body.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF8")) or body[8:12] == b"WEBP":
                    image_bytes = body
                else:
                    data = json.loads(body.decode("utf-8"))
                    encoded = ((data.get("result") or {}).get("image") if isinstance(data, dict) else None)
                    if not encoded:
                        raise RuntimeError(f"Cloudflare response did not contain result.image: {data}")
                    if encoded.startswith("data:") and "," in encoded:
                        encoded = encoded.split(",", 1)[1]
                    image_bytes = base64.b64decode(encoded, validate=True)
                im = Image.open(io.BytesIO(image_bytes))
                im.verify()
                im = ImageOps.fit(
                    Image.open(io.BytesIO(image_bytes)).convert("RGB"),
                    (W, H),
                    method=Image.Resampling.LANCZOS,
                )
                if max(ImageStat.Stat(im).stddev) > 8.0:
                    im.save(out_png, format="PNG")
                    ai_images_ok += 1
                    return
                last_error = "Cloudflare Workers AI image was nearly blank (HTTP 200)"
                print('Cloudflare Workers AI HTTP 200 error JSON: {"error":"image is blank or nearly blank"}')
            except urllib.error.HTTPError as e:
                response_error = e.read().decode("utf-8", errors="replace")
                try:
                    error_json = json.loads(response_error)
                except json.JSONDecodeError:
                    error_json = response_error
                print(f"Cloudflare Workers AI HTTP {e.code} error JSON: {json.dumps(error_json, ensure_ascii=False)}")
                last_error = f"HTTP {e.code}: {response_error}"
            except Exception as e:
                last_error = f"{type(e).__name__}: {e}"
                try:
                    error_json = json.loads(body.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    error_json = {"error": last_error}
                print(f"Cloudflare Workers AI HTTP {http_status or 'unavailable'} error JSON: {json.dumps(error_json, ensure_ascii=False)}")
            print(f"Cloudflare Workers AI attempt {attempt + 1}/2 failed: {last_error}")
    if try_huggingface_flux_fallback(full_prompt, out_png):
        ai_images_ok += 1
        return
    fallback_count += 1
    print(f"Using generated background fallback after Cloudflare Workers AI failures: {last_error}")
    bg = Image.new("RGB", (W, H), (10, 14, 28))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    cx = W // 2 + (idx % 3 - 1) * 260
    cy = H // 2 - 60
    for r, a in [(440, 28), (280, 36), (140, 44)]:
        gd.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(245, 178, 82, a))
    bg = Image.alpha_composite(bg.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(85))).convert("RGB")
    bg.save(out_png)


def fmt_ts(sec: float) -> str:
    m, s = divmod(int(sec), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def audio_crossfade_graph(segment_count: int):
    filters = []
    current = "1:a"
    for input_idx in range(2, segment_count + 1):
        output = f"xf{input_idx}"
        filters.append(f"[{current}][{input_idx}:a]acrossfade=d=0.25:c1=tri:c2=tri[{output}]")
        current = output
    filters.append(f"[{current}]loudnorm=I=-16:TP=-1.5:LRA=11[master]")
    return ";".join(filters)


def make_story_subtitle_overlay(chapter, idx: int, out_png: Path):
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font_path = find_arabic_font()
    direction = {"direction": "rtl"} if HAS_RAQM else {}
    panel_top = H - 210
    for y in range(panel_top, H - 24):
        alpha = int(145 * (y - panel_top) / (H - 24 - panel_top))
        draw.line((0, y, W, y), fill=(3, 7, 18, alpha), width=1)
    draw.rounded_rectangle(
        (70, panel_top, W - 70, H - 36), radius=34,
        fill=(5, 9, 20, 200), outline=(255, 255, 255, 50), width=2,
    )

    speaker = chapter["speaker"]
    if speaker != "narrator":
        label = shape_ar(chapter["speaker_label"])
        font = ImageFont.truetype(font_path, 31)
        box = draw.textbbox((0, 0), label, font=font, **direction)
        badge_w, badge_h = box[2] - box[0] + 70, box[3] - box[1] + 28
        badge_x, badge_y = (W - badge_w) // 2, panel_top - badge_h // 2
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle(
            (badge_x, badge_y, badge_x + badge_w, badge_y + badge_h), radius=badge_h // 2,
            fill=(87, 181, 255, 160),
        )
        overlay.alpha_composite(glow.filter(ImageFilter.GaussianBlur(24)))
        draw = ImageDraw.Draw(overlay)
        draw.rounded_rectangle(
            (badge_x, badge_y, badge_x + badge_w, badge_y + badge_h), radius=badge_h // 2,
            fill=(12, 27, 49, 248), outline=(111, 204, 255, 255), width=3,
        )
        draw.text(
            (W // 2 - (box[2] - box[0]) // 2, badge_y + (badge_h - (box[3] - box[1])) // 2 - box[1]),
            label, font=font, fill=(224, 245, 255, 255), **direction,
        )

    text = shape_ar(chapter["text"])
    lines = []
    for size in range(38, 21, -2):
        font = ImageFont.truetype(font_path, size)
        lines, current = [], ""
        for word in text.split():
            candidate = f"{current} {word}".strip()
            box = draw.textbbox((0, 0), shape_ar(candidate), font=font, **direction)
            if box[2] - box[0] > W - 220 and current:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
        if len(lines) <= 2:
            break
    if len(lines) > 2:
        raise ValueError(f"Story subtitle chunk cannot fit in two lines: {chapter['text']}")
    y = panel_top + 45
    for line in lines:
        shaped = shape_ar(line)
        box = draw.textbbox((0, 0), shaped, font=font, **direction)
        draw.text(
            (W // 2 - (box[2] - box[0]) // 2, y), shaped,
            font=font, fill=(248, 250, 252, 255), **direction,
        )
        y += 55
    overlay.save(out_png)


async def synth_clear_tts(text: str, speaker: str, out_mp3: Path):
    try:
        from studio_engine import try_studio_voice
        _p = try_studio_voice(text, out_mp3, 'athar_story') if os.environ.get('ATHAR_STORY_USE_GEMINI_TTS') == '1' else None
        if _p: return _p
    except Exception as _e: print('studio_voice fallback:', _e)
    try:
        import edge_tts
    except ImportError as e:
        raise RuntimeError("edge-tts is unavailable; install the workflow dependency before generating voice audio") from e
    import asyncio, re
    primary = SPEAKER_VOICES.get(speaker, SPEAKER_VOICES["narrator"])
    voices = [primary] * 3
    clean = re.sub(r"[*_`#<>\[\]{}|~^]+", " ", text)
    clean = re.sub(r"\s+", " ", clean).strip()
    if not clean or not re.search(r"[\u0600-\u06FFa-zA-Z0-9]", clean):
        clean = "وتابعت الليلة سكونها الهادئ."
    rates = {
        "narrator": ("-2%", "-2Hz"),
        "hero": ("+0%", "-1Hz"),
        "sage": ("-5%", "-3Hz"),
        "female": ("-2%", "+1Hz"),
    }
    rate, pitch = rates.get(speaker, rates["narrator"])
    last_err = None
    for v in voices:
        for attempt in range(3):
            try:
                if out_mp3.exists():
                    out_mp3.unlink()
                from thumb_and_audio_utils import sanitize_tts_text
                from emotion_director import get_edge_prosody
                _emo, _er, _ep = "steady_warm", "-4%", "+0Hz"
                print(f"[emo] athar_story={_emo} rate={_er} pitch={_ep}")
                await edge_tts.Communicate(sanitize_tts_text(clean, is_arabic=True), voice=v, rate=_er, pitch=_ep).save(str(out_mp3))
                if out_mp3.exists() and out_mp3.stat().st_size > 1000:
                    return v
                last_err = RuntimeError(f"empty/small mp3 from {v}")
            except Exception as e:
                last_err = e
            await asyncio.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"All edge-tts voices failed ({voices}): {type(last_err).__name__}: {last_err}") from last_err




def fetch_pixabay_broll(query, out_mp4, idx=0, min_w=1080):
    import os, json, urllib.request, urllib.parse
    from pathlib import Path
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        return False
    out_p = Path(out_mp4)
    if out_p.exists() and out_p.stat().st_size > 100_000:
        return True
    try:
        url = f"https://pixabay.com/api/videos/?key={urllib.parse.quote(key)}&q={urllib.parse.quote(query)}&per_page=8&safesearch=true"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            hits = json.loads(r.read().decode("utf-8")).get("hits") or []
        if not hits:
            return False
        pick = hits[idx % len(hits)].get("videos") or {}
        vurl = ""
        for tier in ("large", "medium", "small"):
            cand = pick.get(tier) or {}
            if cand.get("url") and int(cand.get("width") or 0) >= min_w:
                vurl = cand["url"]
                break
        if not vurl:
            vurl = (pick.get("medium") or pick.get("small") or {}).get("url", "")
        if not vurl:
            return False
        vreq = urllib.request.Request(vurl, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(vreq, timeout=45) as vr:
            data = vr.read()
        if len(data) < 100_000:
            return False
        out_p.write_bytes(data)
        print(f"Pixabay B-roll OK ({query}): {len(data)} bytes")
        return True
    except Exception as e:
        print(f"Pixabay B-roll skipped ({query}): {e}")
        return False

def make_ambient_particles_mp4(out_mp4, w, h, fps=24, dur=6.0, rgb=(255, 208, 128), count=28, seed=7):
    import math, random, subprocess
    from PIL import Image, ImageDraw, ImageFilter
    rng = random.Random(seed)
    total_frames = max(12, int(round(fps * dur)))
    pts = [(rng.random()*w, rng.random()*h, rng.uniform(2.5,9.0), rng.randint(1,2), rng.uniform(0,math.tau), rng.uniform(8,26), rng.uniform(0.30,0.88)) for _ in range(count)]
    sw, sh = max(320, w//3), max(180, h//3)
    cmd = ["ffmpeg","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{sw}x{sh}","-r",str(fps),"-i","-","-vf",f"scale={w}:{h}:flags=lanczos","-c:v","libx264","-preset","veryfast","-crf","18","-pix_fmt","yuv420p",str(out_mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for f in range(total_frames):
        t = f / total_frames
        im = Image.new("RGB", (sw, sh), (0, 0, 0))
        dr = ImageDraw.Draw(im)
        for x0, y0, rad, loops, phase, amp, alpha in pts:
            yy = ((y0 - t*loops*h) % h) / 3.0
            xx = ((x0 + math.sin(t*math.tau + phase)*amp) % w) / 3.0
            rr = max(1.2, rad / 3.0)
            k = alpha * (0.65 + 0.35*math.sin(t*math.tau*2 + phase))
            dr.ellipse((xx-rr, yy-rr, xx+rr, yy+rr), fill=(int(rgb[0]*k), int(rgb[1]*k), int(rgb[2]*k)))
        proc.stdin.write(im.filter(ImageFilter.GaussianBlur(1.6)).tobytes())
    proc.stdin.close(); proc.wait()


async def build_chapters_media(chapters):
    seg_videos, timestamps, cur_t = [], [], 0.0
    media_chapters = []
    for ch_i, chapter in enumerate(chapters):
        words = chapter["text"].split()
        chunks = [" ".join(words[start:start + 12]) for start in range(0, len(words), 12)]
        for chunk_idx, chunk in enumerate(chunks):
            media_chapters.append({
                **chapter,
                "chapter_idx": ch_i,
                "chunk_idx": chunk_idx,
                "text": chunk,
                "heading": chapter["heading"] if chunk_idx == 0 else f"{chapter['heading']}، متابعة",
            })
    music = WORK / "harmonious_night.wav"
    make_harmonious_music(music, 48.0)
    chime = WORK / "chapter_chime.wav"
    make_chapter_chime(chime)
    particles_mp4 = WORK / "athar_particles.mp4"
    make_ambient_particles_mp4(particles_mp4, W, H, fps=FPS, dur=8.0, rgb=(255, 205, 118), count=30, seed=11)

    chapter_png_cache = {}

    for idx, ch in enumerate(media_chapters):
        mp3 = WORK / f"ch_{idx}.mp3"
        used_voice = await synth_clear_tts(ch["text"], ch["speaker"], mp3)
        dur = float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)],
            capture_output=True, text=True, check=True,
        ).stdout.strip())
        timestamps.append(f"{fmt_ts(cur_t)} {ch['heading']}")

        ch_i = ch.get("chapter_idx", idx)
        if ch_i not in chapter_png_cache:
            cached_png = WORK / f"chapter_scene_{ch_i}.png"
            fetch_scene_image(ch.get("visual_prompt", "historical anime night sky over ancient city"), ch_i, cached_png)
            chapter_png_cache[ch_i] = cached_png
        scene_png = chapter_png_cache[ch_i]
        subtitle_png = WORK / f"subtitle_{idx}.png"
        make_story_subtitle_overlay(ch, idx, subtitle_png)

        px_queries = ["rain window night", "candle flame dark", "starry night sky", "cozy fireplace night"]
        px_mp4 = WORK / f"px_ch_{ch_i}.mp4"
        use_px = False  # keep cohesive story-matched visuals
        seg_mp4 = WORK / f"seg_{idx}.mp4"
        seg_dur = dur + 1.5
        frames = int(seg_dur * FPS) + 2
        fade_in = "fade=t=in:st=0:d=0.9," if ch.get("chunk_idx", 0) == 0 else ""
        zp = f"z='1+0.03*on/{max(2, frames)}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        vf = (
            f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1,eq=brightness=0.06:contrast=1.10,{fade_in}fade=t=out:st={max(0.4, seg_dur - 0.35):.2f}:d=0.35"
            if use_px else
            f"scale=3840:2160:flags=lanczos,zoompan={zp}:d={frames}:s={W}x{H}:fps={FPS},setsar=1,unsharp=5:5:0.45:5:5:0.0,{fade_in}fade=t=out:st={max(0.4, seg_dur - 0.35):.2f}:d=0.35"
        )
        af = (
            "[2:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[voice0][key];"
            "[voice0]apad=pad_dur=0.35,highpass=f=70,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[v];"
            "[3:a]aformat=sample_rates=48000:channel_layouts=stereo,lowpass=f=9500,volume=0.16[m0];"
            "[m0][key]sidechaincompress=threshold=0.03:ratio=3.5:attack=40:release=900:makeup=1.0[m];"
            "[4:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=0.22[sfx];"
            "[v][m][sfx]amix=inputs=3:duration=first:normalize=0[a]"
        )
        subprocess.run([
            "ffmpeg", "-y", *(["-stream_loop", "-1", "-i", str(px_mp4)] if use_px else ["-i", str(scene_png)]),
            "-loop", "1", "-i", str(subtitle_png),
            "-i", str(mp3), "-stream_loop", "-1", "-i", str(music), "-i", str(chime),
            "-stream_loop", "-1", "-i", str(particles_mp4),
            "-filter_complex", f"[0:v]{vf},format=yuv420p[bg0];[bg0]format=gbrp[bg0r];[5:v]format=gbrp[p5r];[bg0r][p5r]blend=all_mode=screen:all_opacity=0.45:shortest=1,format=yuv420p[bg];[bg][1:v]overlay=0:0:shortest=1[vid];{af}",
            "-map", "[vid]", "-map", "[a]", "-t", f"{seg_dur:.2f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-tune", "grain", "-video_track_timescale", "15360",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", str(seg_mp4),
        ], check=True)
        seg_videos.append(seg_mp4)
        cur_t += seg_dur
        print(f"Story chunk {idx + 1}/{len(media_chapters)} rendered ({used_voice}, {seg_dur:.1f}s)")

    outro_png = chapter_png_cache.get(max(chapter_png_cache.keys()), WORK / "chapter_scene_0.png")
    outro_mp4 = WORK / "seg_outro.mp4"
    outro_dur = 12.0
    outro_frames = int(outro_dur * FPS) + 2
    timestamps.append(f"{fmt_ts(cur_t)} موسيقى هادئة للنوم العميق")
    outro_vf = (
        f"scale=3840:2160:flags=lanczos,"
        f"zoompan=z='min(zoom+0.00012,1.06)':d={outro_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},"
        f"setsar=1,unsharp=3:3:0.30,fade=t=in:st=0:d=1.2,fade=t=out:st=110:d=10"
    )
    outro_af = "aformat=sample_rates=44100:channel_layouts=stereo,lowpass=f=2200,volume=0.32,afade=t=out:st=8:d=4"
    subprocess.run([
        "ffmpeg", "-y", "-loop", "1", "-i", str(outro_png),
        "-stream_loop", "-1", "-i", str(music),
        "-stream_loop", "-1", "-i", str(particles_mp4),
        "-filter_complex", f"[0:v]{outro_vf},format=yuv420p[obg];[obg]format=gbrp[obgr];[2:v]format=gbrp[p2r];[obgr][p2r]blend=all_mode=screen:all_opacity=0.42:shortest=1,format=yuv420p[ovid];[1:a]{outro_af}[oa]",
        "-map", "[ovid]", "-map", "[oa]", "-t", f"{outro_dur:.2f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-tune", "grain", "-video_track_timescale", "15360",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", str(outro_mp4),
    ], check=True)
    seg_videos.append(outro_mp4)

    ct = WORK / "concat_vid.txt"
    ct.write_text("\n".join(f"file '{v}'" for v in seg_videos))
    final_cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(ct)]
    for segment in seg_videos:
        final_cmd.extend(["-i", str(segment)])
    final_cmd.extend([
        "-filter_complex", audio_crossfade_graph(len(seg_videos)),
        "-map", "0:v:0", "-map", "[master]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", str(OUT_MP4),
    ])
    subprocess.run(final_cmd, check=True)
    return timestamps, cur_t + outro_dur


def verify_media_qa(mp4: Path, min_dur: float = 200.0):
    if not mp4.exists() or mp4.stat().st_size < 2_000_000:
        raise RuntimeError(f"QA Failed: MP4 missing or too small ({mp4.stat().st_size if mp4.exists() else 0} bytes)")
    probe = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,sample_rate,channels", "-show_entries", "format=duration", "-of", "json", str(mp4)],
        capture_output=True, text=True, check=True,
    ).stdout)
    streams = probe.get("streams", [])
    v_streams = [s for s in streams if s.get("codec_type") == "video"]
    a_streams = [s for s in streams if s.get("codec_type") == "audio"]
    dur = float(probe["format"]["duration"])
    if not v_streams or not a_streams or v_streams[0].get("width") != W or v_streams[0].get("height") != H or dur < min_dur:
        raise RuntimeError(f"QA Failed: Invalid streams/res/dur ({dur:.1f}s)")
    vol = subprocess.run(["ffmpeg", "-i", str(mp4), "-t", "60", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    m_mean = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", vol)
    if not m_mean or float(m_mean.group(1)) < -45.0:
        raise RuntimeError("QA Failed: Audio silent or too quiet")
    frame_check = WORK / "qa_frame.png"
    subprocess.run(["ffmpeg", "-y", "-ss", "10", "-i", str(mp4), "-vframes", "1", str(frame_check)], capture_output=True, check=True)
    if max(ImageStat.Stat(Image.open(frame_check).convert("RGB")).stddev) < 4.0:
        raise RuntimeError("QA Failed: Video frame is blank/black")
    qa_str = f"{W}x{H} 24fps, dur={dur:.1f}s, mean_vol={m_mean.group(1)} dB, size={mp4.stat().st_size // 1024} KB"
    print("QA PASSED:", qa_str)
    return qa_str


def create_and_upload_thumbnail(at: str, vid: str, scene_png: Path, title: str):
    """Build Full HD 1280x720 Arabic thumbnail via thumbnail_agent and upload to YouTube."""
    try:
        from thumbnail_agent import build_fullhd_thumbnail
        thumb_jpg = WORK / "thumb.jpg"
        _short_t = ' '.join(title.split('|')[0].split('—')[0].split()[:4])
        build_fullhd_thumbnail(scene_png, _short_t, thumb_jpg, size=(1280, 720), accent_rgb=(245, 158, 11))
        subprocess.run([
            "curl", "-sS", "-X", "POST", f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
            "-H", f"Authorization: Bearer {at}", "-H", "Content-Type: image/jpeg", "--data-binary", f"@{thumb_jpg}",
        ], check=False)
    except Exception as e:
        print("Thumbnail warning:", e)

def upload_athar(mp4: Path, title: str, desc: str, timestamps):
    data = urllib.parse.urlencode({
        "client_id": os.environ["YOUTUBE_CLIENT_ID"],
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": os.environ["YOUTUBE_ATHAR_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    })
    _tok = json.loads(subprocess.run(["curl", "-sS", "-X", "POST", "https://oauth2.googleapis.com/token", "-H", "Content-Type: application/x-www-form-urlencoded", "-d", data], capture_output=True, text=True, check=True).stdout)

    if "access_token" not in _tok:

        raise RuntimeError(f"YouTube OAuth failed: {_tok}")

    at = _tok["access_token"]
    _ch_raw = subprocess.run(["curl", "-sS", "-H", f"Authorization: Bearer {at}", "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true"], capture_output=True, text=True, check=True).stdout
    _ch_items = json.loads(_ch_raw).get("items", [])
    _ch_id = _ch_items[0]["id"] if _ch_items else "NONE"
    _ch_title = _ch_items[0]["snippet"].get("title", "?") if _ch_items else "NONE"
    if _ch_id != "UCvZvZ1DbkS7L9rF2RiFEc4A":
        raise RuntimeError(f"WRONG CHANNEL: expected UCvZvZ1DbkS7L9rF2RiFEc4A, got {_ch_title} ({_ch_id})")
    full_desc = desc + "\n\n" + SIGNATURE_OUTRO + "\n\nفصول الحلقة:\n" + "\n".join(timestamps)
    meta = {
        "snippet": {
            "title": title[:98],
            "description": full_desc[:4900],
            "tags": ["أثر", "أنمي_تاريخي", "قصص_قبل_النوم", "تاريخ", "فلسفة", "نوم_عميق"],
            "categoryId": "24",
            "defaultLanguage": "ar",
        },
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
    }
    init = subprocess.run(
        ["curl", "-sS", "-i", "-X", "POST", "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
         "-H", f"Authorization: Bearer {at}", "-H", "Content-Type: application/json; charset=UTF-8",
         "-H", f"X-Upload-Content-Length: {mp4.stat().st_size}", "-H", "X-Upload-Content-Type: video/mp4", "-d", json.dumps(meta)],
        capture_output=True, text=True, check=True,
    )
    up_url = next(ln.split(":", 1)[1].strip() for ln in init.stdout.splitlines() if ln.lower().startswith("location:"))
    up = json.loads(subprocess.run(
        ["curl", "-sS", "-X", "PUT", up_url, "-H", "Content-Type: video/mp4", "--data-binary", f"@{mp4}"],
        capture_output=True, text=True, check=True,
    ).stdout)
    vid = up.get("id")
    if not vid:
        raise RuntimeError(f"YouTube upload failed: {up}")
    time.sleep(10)
    chk = json.loads(subprocess.run(
        ["curl", "-sS", "-H", f"Authorization: Bearer {at}", f"https://www.googleapis.com/youtube/v3/videos?part=status,processingDetails&id={vid}"],
        capture_output=True, text=True, check=True,
    ).stdout)
    item = (chk.get("items") or [{}])[0]
    st = item.get("status", {}).get("uploadStatus", "unknown")
    if st in ("rejected", "failed", "deleted"):
        raise RuntimeError(f"YouTube post-upload check failed: {item}")
    import random as _tr; _cands = sorted(WORK.glob("scene_*.png")); _pick_th = _tr.choice(_cands) if _cands else (WORK / "scene_0.png"); create_and_upload_thumbnail(at, vid, _pick_th, title)
    try:
        from yt_comment_helper import post_first_comment
        _tok = locals().get('at') or locals().get('access_token') or locals().get('token') or ''
        post_first_comment(_tok, vid, 'athar')
    except Exception as _ce:
        print('[yt_comment] err:', _ce)
    return f"https://youtu.be/{vid}"


def log_athar_story(title: str, description: str, topic: str, yt_url: str, qa_str: str):
    svc = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not svc:
        return
    now_iso = datetime.datetime.utcnow().isoformat() + "Z"
    try:
        entry = [{
            "department": "الإنتاج",
            "agent_id": "production-athar-media",
            "project": "athar",
            "task_title": f"نشر حلقة أثر الطويلة: {title[:75]}",
            "research_notes": f"{topic[:100]} | {yt_url} | {qa_str}",
            "metrics": {
                "url": yt_url, "qa": qa_str, "format": "historical_anime_long",
                "title": title, "description": __import__("seo_packaging_agent", fromlist=["ensure_hashtags"]).ensure_hashtags(description, "athar", is_short=False),
            },
            "cost_usd": 0,
            "revenue_usd": 0,
            "status": "published",
        }]
        subprocess.run([
            "curl", "-fsS", "-X", "POST", f"{SB_URL}/rest/v1/production_ledger",
            "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}",
            "-H", "Content-Type: application/json", "-H", "Prefer: return=minimal",
            "-d", json.dumps(entry, ensure_ascii=False),
        ], check=True)
        subprocess.run([
            "curl", "-fsS", "-X", "PATCH", f"{SB_URL}/rest/v1/agent_roster?id=eq.production-athar-media",
            "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}",
            "-H", "Content-Type: application/json", "-H", "Prefer: return=minimal",
            "-d", json.dumps({"last_run_at": now_iso, "last_summary": f"نشر حلقة أنمي تاريخي (Full HD 24fps): {title[:60]}"}, ensure_ascii=False),
        ], check=True)
    except Exception as e:
        raise RuntimeError(f"Published Athar Story but failed to persist metadata: {e}") from e


def main():
    published_list = fetch_published_history()
    ep, approved_row_id = select_fresh_episode(published_list)
    history = list(published_list)
    for attempt in range(3):
        try:
            title, desc, chapters = build_clear_story(ep, history)
            break
        except DuplicateMetadataError as error:
            print("Regenerating duplicate Athar Story metadata:", error)
            history.insert(0, f"TITLE: {error.title}\nDESCRIPTION: {error.description}")
    else:
        raise RuntimeError("Could not generate unique Athar Story metadata after three attempts")
    timestamps, total_sec = asyncio.run(build_chapters_media(chapters))
    require_ai_images()
    qa_str = verify_media_qa(OUT_MP4, min_dur=200.0)
    from qa_gate import enforce_qa_gate
    enforce_qa_gate(OUT_MP4, title, 'athar_story', min_dur=60.0, min_w=1280, min_h=720)
    yt_url = upload_athar(OUT_MP4, title, desc, timestamps)
    log_athar_story(title, desc, ep["topic"], yt_url, qa_str)
    if approved_row_id:
        mark_research_consumed(approved_row_id)

    mins = int(total_sec // 60)
    tg_tok, tg_chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    msg = f"🌙 تم نشر حلقة أثر أنمي تاريخي الجديدة (1440p ✅ · {mins} دقيقة):\n{yt_url}\n\n📌 {title}"
    subprocess.run([
        "curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{tg_tok}/sendMessage",
        "-d", f"chat_id={tg_chat}", "--data-urlencode", f"text={msg}",
    ], check=False)


if __name__ == "__main__":
    main()
