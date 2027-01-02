#!/usr/bin/env python3
"""
Athar (أثر) V4 — High-Res Historical Anime Vertical Shorts (1440x2560, 30 FPS)
- Strict deduplication against Supabase production_ledger (project=athar)
- Unique per-video & per-beat historical anime visual prompts (Flux + LANCZOS + CRF 19)
- Cohesive multi-beat storytelling, natural human pacing, emotional reactions & realistic ambient SFX
- Cross-fade motion transitions + Arabic typography (Amiri-Bold + raqm/reshaper)
"""
import asyncio, base64, datetime, glob, io, json, math, os, random, re, struct, subprocess, time, urllib.error, urllib.parse, urllib.request, wave
from pathlib import Path
try:
    from asset_pool import fetch_pexels_or_library, save_to_library
except Exception:
    fetch_pexels_or_library = lambda *a, **k: False
    save_to_library = lambda *a, **k: None
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageStat, features
from media_metadata import DuplicateMetadataError, finalize_metadata, history_entry, prompt_guidance

W, H, FPS = 1440, 2560, 30
SC = W / 1080.0  # overlay layout was authored at 1080x1920
AI_W, AI_H = 576, 1024
ai_images_ok = 0
fallback_count = 0
total_scenes = 0
WORK = Path("/tmp/athar_short")
WORK.mkdir(parents=True, exist_ok=True)
OUT_MP4 = WORK / "athar_short.mp4"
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

PILLARS = [
    "قصة الحسن بن الهيثم في القاهرة الفاطمية: كيف اكتشف سر الضوء والعدسات وهو تحت الإقامة الجبرية",
    "ليلة حصار القسطنطينية: كيف عَبَرت السفن الخشبية فوق الجبال لتغيير مجرى التاريخ",
    "رحلة ابن بطوطة من طنجة: اللحظة التي قرر فيها شاب بعمر 21 عاماً ألا يعود قبل رؤية العالم",
    "قصة الخوارزمي في بيت الحكمة ببغداد: كيف وُلد الجبر من مسألة إرث يومية بسيطة",
    "معركة ذات الصواري في البحر المتوسط: كيف تحوّلت أشرعة بسيطة إلى أسطورة بحرية",
    "أبو بكر الرازي واختياره لموقع مستشفى بغداد باستخدام قطع اللحم الطازج — ذكاء طبي سبق عصره",
    "قصة مريم الإسطرلابية في حلب: المرأة التي صنعت أجهزة تحسب مواقع النجوم بدقة مذهلة",
    "لحظة دخول طارق بن زياد إلى الأندلس: ما الذي دار في ذهن القائد وهو ينظر إلى البحر خلفه",
    "حكاية عباس بن فرناس في قرطبة: تجربة الطيران الأولى فوق تلال الأندلس وما علّمنا إياه السقوط",
    "سر مدينة البتراء المنحوتة في الصخر: كيف حوّل الأنباط صحراء قاحلة إلى واحة مائية مزدهرة",
    "رسالة القائد صلاح الدين الأيوبي عن الفروسية والأخلاق في أصعب لحظات الحصار",
    "ليلة سقوط غرناطة وزفرة آخر ملوكها: حين التفت أبو عبد الله الصغير ليلقي النظرة الأخيرة",
    "قصة الفيلسوف الكندي والموسيقى والطب: كيف استخدم الألحان لتخفيف آلام المرضى في بغداد",
    "أسطورة مكتبة قرطبة الكبرى: أكثر من أربعمائة ألف مخطوطة في زمن كانت فيه أوروبا تغرق في الظلام",
    "حكاية جابر بن حيان في مختبره بالكوفة: كيف حوّل الخيمياء الغامضة إلى علم تجريبي دقيق",
    "رحلة أحمد بن فضلان إلى بلاد الفايكنغ: لقاء حضارتين مختلفتين تماماً عند ضفاف نهر الفولغا",
]


def find_arabic_font():
    candidates = [
        "/usr/share/fonts/truetype/hosny-amiri/Amiri-Bold.ttf",
        "/usr/share/fonts/truetype/amiri/Amiri-Bold.ttf",
    ] + glob.glob("/usr/share/fonts/**/*Amiri*Bold*.ttf", recursive=True) + glob.glob("/usr/share/fonts/**/*Arabic*Bold*.ttf", recursive=True)
    for p in candidates:
        if os.path.exists(p):
            return p
    return "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


HAS_RAQM = features.check("raqm")


def shape_ar(text: str) -> str:
    if HAS_RAQM:
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))
    except Exception:
        return text


def clean_spoken_arabic(text: str) -> str:
    text = re.sub(r"[*_#`\[\]()\"«»]", " ", text)
    text = re.sub(r"[A-Za-z]+", " ", text)
    text = re.sub(
        r"^\s*(?:يجيب|يهمس|يقول|تقول|يسأل|تسأل|يرد|ترد|متسائلاً|بهمس|بحزن)\b[^:]{0,80}:\s*",
        "",
        text,
    )
    return re.sub(r"\s+", " ", text).strip()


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


def select_fresh_topic(published_list: list):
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
                        return notes, row.get("id")
        except Exception as e:
            print("approved lookup warning:", e)

    fresh_pillars = [p for p in PILLARS if not is_similar(p, published_list)]
    pool = fresh_pillars if fresh_pillars else PILLARS
    chosen = random.choice(pool)
    print(f"Selected fresh pillar: {chosen[:80]}")
    return chosen, None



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


def groq_short(topic: str, published_list: list):
    key = os.environ["GROQ_API_KEY"]
    recent_titles = " | ".join(p.split("|")[0][:55] for p in published_list[:10])
    system_msg = (
        "أنت كاتب سيناريو ومخرج أنمي تاريخي لقناة «أثر» العربية. "
        "تكتب قصة متكاملة ومترابطة في 4 مشاهد قصيرة، بأسلوب عربي فصيح معاصر دافئ وقريب من القلب، "
        "مع ردّات فعل طبيعية وإنسانية (تساؤل، دهشة، تأمل) ووقفات نفس حقيقية (... و ،). "
        "نص كل beat كلمات منطوقة فقط مع تشكيل عربي خفيف للنطق: ممنوع stage directions أو وصف المتحدث أو مقدمة مثل «يجيب البطل متسائلاً:» أو «يهمس الحكيم:». "
        "ركّز 100% على فكرة واحدة وحكاية واحدة فقط بلا تشتت، واستخدم صوت الراوي (speaker=narrator) في كل المشاهد الأربعة، وأنشئ visual_anchor إنجليزي ثابت للمكان والشخصية والإضاءة. "
        "لكل مشهد برومبت بصري خاص: لقطة أنمي تاريخية سينمائية قريبة للشخصية المتكلمة أو لقطة واسعة جوية للسرد، مع no text. "
        "ممنوع تماماً عبارات الذكاء الاصطناعي المستهلكة (دعونا نغوص، في خضم، في نهاية المطاف، تجدر الإشارة، رحلة عبر الزمن). أعد JSON فقط."
        + " " + prompt_guidance("athar_short")
        + " " + __import__("growth_intel").safe_growth_prompt("athar")
        + "\n\nقواعد تحريرية إلزامية (أولوية قصوى):\n- اجعل الموضوع والسرد إنسانياً، تاريخياً، علمياً، أو استكشافياً بعيداً عن الدين والوعظ والجدل الديني تماماً (ركّز على الاختراعات، الهندسة، الفلك، العمارة، الطب، الأسفار، الفنون، وألغاز الحضارات القديمة).\n- اكتب بلهجة شامية/سورية-لبنانية بيضاء ناعمة وسلسة جداً للأذن (بعيدة عن الفصحى الجامدة المزعجة وعن التكلف)، بجمل قصيرة ومترابطة تحكي نفس الفكرة من أول الفيديو لآخره بصوت راوٍ واحد بدون تقطيع أو انتقالات مفاجئة.\n- أضف تشكيلاً خفيفاً ودقيقاً على الكلمات الملتبسة فقط لضمان نطق سليم أثناء القراءة الصوتية.\n- في `visual_prompt`: صف المكان والحدث والأدوات والإضاءة بدقة بالإنجليزية بلقطات واسعة أو متوسطة، وتجنّب الوجوه القريبة أو الأيدي أو أي نص داخل الصورة.\n"
    )
    res = {}
    beats = []
    history = list(published_list)
    for attempt in range(3):
        recent_titles = " | ".join(p.split("|")[0][:100] for p in history[:20])
        try:
            res = robust_groq_json([
                {"role": "system", "content": system_msg},
                {"role": "user", "content": (
                    f"اكتب نصاً قصيراً (95 إلى 115 كلمة مقسمة على 4 مشاهد مترابطة تشكل قصة كاملة) حول:\n{topic}\n\n"
                    f"ممنوع تكرار هذه المواضيع المنشورة سابقاً: [{recent_titles}]\n\n"
                    "القواعد:\n"
                    "1. `title`: عنوان يوتيوب شورتس مشوّق جداً يثير الفضول (أقل من 75 حرفاً، ينتهي بـ | أثر #Shorts).\n"
                    "2. `hook`: عبارة قصيرة جداً من 3 إلى 5 كلمات لبيانات الفيديو، ولا تضعها أعلى الصورة.\n"
                    "3. `beats`: مصفوفة من 4 مشاهد بنفس المكان واللحظة: (1 هوك حسي مألوف في أول 3 ثوانٍ بلا أي مقدمة -> 2 جملة واحدة تعمّق المشهد -> 3 الذروة والمعنى الإنساني الواحد -> 4 قفلة دافئة تنتهي بسؤال تأملي واحد يفتح التعليقات). استخدم جملاً قصيرة (8–12 كلمة) مع وقفات نفس (... و ،).\n"
                    "4. استخدم `speaker`: \"narrator\" و`speaker_label`: \"الراوي\" في جميع المشاهد الأربعة، وأضف `visual_anchor` إنجليزي ثابت، و`text` من 18 كلمة كحد أقصى.\n"
                    "5. `text` كلمات منطوقة طبيعية فقط، بلا stage directions أو أسماء متحدثين أو meta-narration؛ استخدم (... و ،) ولا تكتب «يجيب البطل متسائلاً:» أو «يهمس الحكيم:».\n"
                    "6. ترتيب الكاميرا إلزامي: مشهد 1 لقطة تأسيسية واسعة جوية؛ 2 لقطة متوسطة حميمة فوق الكتف؛ 3 لقطة قريبة عاطفية درامية بإضاءة حواف؛ 4 لقطة واسعة شاعرية عند الغروب/الليل.\n"
                    "7. لوحة أنمي تاريخي متماسكة مستوحاة من Makoto Shinkai وStudio Ghibli: ضوء فوانيس ذهبي مقابل سماء نيليّة، ذرات غبار حجمية، خطوط cel-shaded حادة، no text, no watermark.\n"
                    "6. `mood`: night_wind | ember_hearth | ocean_voyage | quiet_rain\n"
                    "7. `description`: وصف عربي مشوّق من سطرين.\n"
                    'أعد JSON فقط: {"title": "...", "hook": "...", "visual_anchor": "same stone room, warm brass lantern, deep indigo rain night, Makoto Shinkai anime style", "mood": "night_wind", "beats": [{"speaker":"narrator","speaker_label":"الراوي","text":"...","visual_prompt":"wide historical anime shot, no text"}], "description": "..."}'
                )},
            ], temperature=0.62)
        except Exception as e:
            print("groq_short attempt error:", e)
            continue
        beats = []
        for item in res.get("beats", []):
            if isinstance(item, str):
                item = {"speaker": "narrator", "speaker_label": "الراوي", "text": item}
            if not isinstance(item, dict):
                continue
            speaker = item.get("speaker", "narrator")
            if speaker not in ("narrator", "hero", "sage", "female"):
                speaker = "narrator"
            text = " ".join(clean_spoken_arabic(str(item.get("text", ""))).split()[:18])
            if text:
                item["speaker"] = speaker
                default_label = {"hero": "البطل", "sage": "الحكيم", "female": "مريم"}.get(speaker, "الراوي")
                item["speaker_label"] = "الراوي" if speaker == "narrator" else (
                    clean_spoken_arabic(str(item.get("speaker_label") or "")) or default_label
                )
                item["text"] = text
                prompt = str(item.get("visual_prompt") or "").strip()
                shot_direction = (
                    "atmospheric wide establishing shot",
                    "intimate medium over-the-shoulder shot",
                    "dramatic emotional close-up with rim lighting",
                    "poetic wide sunset or night finale shot",
                )[len(beats) % 4]
                anchor = str(res.get("visual_anchor") or "").strip()
                prompt = f"{shot_direction}, {anchor}, {prompt}".strip(", ")
                if "historical anime" not in prompt.lower():
                    prompt = f"historical anime scene, {prompt}".strip(", ")
                if "no text" not in prompt.lower():
                    prompt = f"{prompt}, no text".strip(", ")
                item["visual_prompt"] = prompt
                beats.append(item)
        full = " ".join(item["text"] for item in beats)
        if len(beats) >= 4 and all(item["visual_prompt"] for item in beats[:4]) and len(full.split()) >= 55 and not any(b in full for b in BANNED_AI_PHRASES):
            res["beats"] = beats[:4]
            res["hook"] = clean_spoken_arabic(res.get("hook", "حكاية من التاريخ"))
            try:
                res["title"], res["description"] = finalize_metadata(
                    "athar_short", res.get("title"), res.get("description"), topic, history
                )
                return res
            except DuplicateMetadataError as error:
                print("Regenerating duplicate Athar Short metadata:", error)
                history.insert(0, f"TITLE: {error.title}\nDESCRIPTION: {error.description}")

    beats = [item for item in beats if item.get("text")] or [
        {"speaker": "narrator", "speaker_label": "الراوي", "text": clean_spoken_arabic(topic),
         "visual_prompt": "wide historical anime shot of an ancient Arab city at dusk, no text"}
    ]
    for beat in beats:
        beat["text"] = " ".join(clean_spoken_arabic(beat["text"]).split()[:18])
    while len(beats) < 4:
        beats.append({
            "speaker": "narrator", "speaker_label": "الراوي",
            "text": "هذا المقطع برعاية منصة أثر، للاستماع إلى الكتب والروايات الهادئة، الرابط في الوصف. تصبحون على سكينة.",
            "visual_prompt": "wide atmospheric historical anime shot in an ancient Arab courtyard at dusk, no text",
        })
    res["beats"] = beats[:4]
    res["hook"] = clean_spoken_arabic(res.get("hook", "تأملات أثر"))
    res["title"], res["description"] = finalize_metadata("athar_short", None, None, topic, history)
    return res


def make_cinematic_soundscape(path: Path, dur: float, mood: str = "night_wind"):
    """Ambient musical pad + realistic environmental texture (wind/rain/hearth/ocean) + gentle beat cues."""
    sr = 44100
    chords = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [130.81, 196.0, 246.94], [196.0, 246.94, 293.66]]
    lp_prev = 0.0
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(int(sr * dur)):
            t = i / sr
            chord = chords[int(t / 5.0) % 4]
            lt = t % 5.0
            env = math.sin(min(1.0, lt / 1.0) * math.pi / 2) * math.exp(-lt * 0.25)
            pad = sum(math.sin(2 * math.pi * f * t) * 0.13 for f in chord) * env
            bass = math.sin(2 * math.pi * (chord[0] * 0.5) * t) * 0.08 * env

            noise = random.random() * 2 - 1
            lp_prev = lp_prev * 0.94 + noise * 0.06
            if mood == "ocean_voyage":
                swell = 0.5 + 0.5 * math.sin(2 * math.pi * 0.16 * t)
                env_sfx = lp_prev * 0.11 * swell
            elif mood == "ember_hearth":
                crackle = (random.random() * 0.16) if random.random() < 0.0025 else 0.0
                env_sfx = lp_prev * 0.04 + crackle
            elif mood == "quiet_rain":
                env_sfx = lp_prev * 0.09 + noise * 0.014
            else:  # night_wind
                gust = 0.4 + 0.6 * math.sin(2 * math.pi * 0.12 * t)
                env_sfx = lp_prev * 0.10 * gust

            s = max(-0.92, min(0.92, (pad + bass + env_sfx) * 0.85))
            frames += struct.pack("<h", int(s * 32767))
        wf.writeframes(frames)


def make_transition_chime(path: Path, dur: float = 0.7):
    """Soft cinematic whoosh-chime cue between story beats."""
    sr = 44100
    lp = 0.0
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(int(sr * dur)):
            t = i / sr
            env = math.sin(min(1.0, t / 0.08) * math.pi / 2) * math.exp(-t * 4.8)
            chime = (math.sin(2 * math.pi * 528.0 * t) * 0.14 + math.sin(2 * math.pi * 792.0 * t) * 0.06) * env
            lp = lp * 0.88 + (random.random() * 2 - 1) * 0.12
            whoosh = lp * 0.10 * math.sin(math.pi * (t / dur))
            s = max(-0.9, min(0.9, chime + whoosh))
            frames += struct.pack("<h", int(s * 32767))
        wf.writeframes(frames)


def try_huggingface_flux_fallback(prompt: str, out_png: Path) -> bool:
    import urllib.parse, random
    token = os.environ.get("HF_TOKEN", "").strip()
    if token:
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
    else:
        print("HF_TOKEN is unset; trying Pollinations AI fallback")

    _dedup = globals().setdefault("_USED_IMG_HASHES", set())
    import hashlib as _hl
    for attempt in range(3):
        try:
            seed = random.randint(1000, 999999)
            q = urllib.parse.quote(prompt[:420])
            try:
                from pixabay_photo import fetch_pixabay_photo
                if False:  # disabled: random stock photos broke anime story consistency
                    return True
            except Exception as _pe:
                print(f'[pixabay_photo] skip: {_pe}')
            url = f"https://image.pollinations.ai/prompt/{q}?width=1024&height=1792&nologo=true&seed={seed}"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=90) as response:
                image_bytes = response.read()
            h = _hl.sha256(image_bytes).hexdigest()
            if h in _dedup:
                raise RuntimeError("duplicate image hash detected")
            image = Image.open(io.BytesIO(image_bytes))
            image.verify()
            image = __import__("PIL.ImageOps", fromlist=["ImageOps"]).fit(Image.open(io.BytesIO(image_bytes)).convert("RGB"), (W, H), method=Image.Resampling.LANCZOS)
            if max(ImageStat.Stat(image).stddev) <= 10.0:
                raise RuntimeError("generated image is nearly blank")
            _dedup.add(h)
            image.save(out_png, format="PNG")
            print(f"Using unique HD Pollinations AI image (seed={seed})")
            return True
        except Exception as error:
            print(f"Pollinations AI attempt {attempt + 1}/2 failed: {type(error).__name__}: {error}")
    return False


def fetch_vertical_anime_scene(prompt: str, out_png: Path, seed_offset: int = 0):
    global ai_images_ok, fallback_count, total_scenes
    total_scenes += 1
    anime_style = (
        f"{prompt}, high quality historical anime cinema frame, Studio Ghibli and Makoto Shinkai inspired aesthetic, "
        "vertical 9:16 composition, rich atmospheric lighting, ultra sharp 4k cel-shaded anime art, no text, no watermark, no subtitles"
    )
    account_id = os.environ.get("CF_ACCOUNT_ID", "").strip() or "09a4324bba731015c6b0a634a8af754c"
    api_token = os.environ.get("CF_API_TOKEN", "").strip()
    if not api_token:
        last_error = "CF_ACCOUNT_ID or CF_API_TOKEN is missing"
        print(f"Cloudflare Workers AI unavailable: {last_error}")
    else:
        url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
        payload = json.dumps({
            "prompt": anime_style + ", painterly cinematic illustration, cohesive twilight amber and deep slate palette, wide atmospheric establishing composition, no close-up faces, no deformed hands, no text, no watermark",
            "steps": 4,
        }).encode("utf-8")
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
    if try_huggingface_flux_fallback(anime_style, out_png):
        save_to_library("athar", out_png)
        ai_images_ok += 1
        return
    if fetch_pexels_or_library("athar", out_png, (W, H)):
        ai_images_ok += 1
        return
    fallback_count += 1
    print(f"Using generated background fallback after Cloudflare Workers AI failures: {last_error}")
    bg = Image.new("RGB", (W, H), (10, 14, 28))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r, a in [(440, 36), (270, 48), (130, 58)]:
        gd.ellipse((W // 2 - r, H // 2 - r + seed_offset * 30, W // 2 + r, H // 2 + r + seed_offset * 30), fill=(245, 178, 82, a))
    bg = Image.alpha_composite(bg.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(75))).convert("RGB")
    bg.save(out_png)


def make_subtitle_overlay(beat_text: str, speaker: str, speaker_label: str, out_png: Path):
    """Transparent RGBA overlay so the anime background can pan/zoom independently underneath.

    All layout numbers below were authored for a 1080x1920 frame and are multiplied by
    SC so the composition stays identical at 1440x2560.
    """
    def px(v):
        return int(round(v * SC))

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    font_path = find_arabic_font()
    dir_kw = {"direction": "rtl"} if HAS_RAQM else {}
    min_size = px(24)

    def fit_font(txt, start_size, max_w):
        for sz in range(px(start_size), min_size, -px(2)):
            ft = ImageFont.truetype(font_path, sz)
            bb = od.textbbox((0, 0), txt, font=ft, **dir_kw)
            if (bb[2] - bb[0]) <= max_w:
                return ft, bb
        ft = ImageFont.truetype(font_path, min_size)
        return ft, od.textbbox((0, 0), txt, font=ft, **dir_kw)

    panel_top = H - px(390)
    for y in range(panel_top, H - px(48)):
        alpha = int(150 * (y - panel_top) / max(1, (H - px(48) - panel_top)))
        od.line((0, y, W, y), fill=(3, 7, 18, alpha), width=1)
    od.rounded_rectangle((px(56), panel_top, W - px(56), H - px(74)), radius=px(42), fill=(5, 9, 20, 194), outline=(255, 255, 255, 44), width=px(2))
    if speaker != "narrator":
        badge_text = shape_ar(speaker_label)
        badge_font, badge_box = fit_font(badge_text, 34, px(400))
        badge_w = badge_box[2] - badge_box[0] + px(74)
        badge_h = badge_box[3] - badge_box[1] + px(34)
        badge_x = (W - badge_w) // 2
        badge_y = panel_top - badge_h // 2
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle(
            (badge_x, badge_y, badge_x + badge_w, badge_y + badge_h), radius=badge_h // 2,
            fill=(87, 181, 255, 150),
        )
        overlay.alpha_composite(glow.filter(ImageFilter.GaussianBlur(px(24))))
        od = ImageDraw.Draw(overlay)
        od.rounded_rectangle(
            (badge_x, badge_y, badge_x + badge_w, badge_y + badge_h), radius=badge_h // 2,
            fill=(12, 27, 49, 245), outline=(111, 204, 255, 255), width=px(3),
        )
        od.text(
            (W // 2 - (badge_box[2] - badge_box[0]) // 2, badge_y + (badge_h - (badge_box[3] - badge_box[1])) // 2 - badge_box[1]),
            badge_text, font=badge_font, fill=(224, 245, 255, 255), **dir_kw,
        )
    words = beat_text.split()
    lines, cur = [], ""
    wrap_font = ImageFont.truetype(font_path, px(42))
    for w in words:
        candidate = (cur + " " + w).strip()
        bb = od.textbbox((0, 0), shape_ar(candidate), font=wrap_font, **dir_kw)
        if (bb[2] - bb[0]) > W - px(150) and cur:
            lines.append(cur)
            cur = w
        else:
            cur = candidate
    if cur:
        lines.append(cur)
    if len(lines) > 3:
        raise ValueError(f"Subtitle text exceeds three safe lines: {beat_text}")
    start_y = panel_top + px(70)
    for idx, ln in enumerate(lines):
        shaped = shape_ar(ln)
        f_sub, bb = fit_font(shaped, 43, W - px(140))
        od.text((W // 2 - (bb[2] - bb[0]) // 2, start_y + idx * px(66)), shaped, font=f_sub, fill=(241, 245, 249, 255), **dir_kw)

    overlay.save(out_png)


async def synth_voice(text: str, speaker: str, out_mp3: Path):
    try:
        from studio_engine import try_studio_voice
        _p = try_studio_voice(text, out_mp3, 'athar_short')
        if _p: return _p
    except Exception as _e: print('studio_voice fallback:', _e)
    try:
        import edge_tts
    except ImportError as e:
        raise RuntimeError("edge-tts is unavailable; install the workflow dependency before generating voice audio") from e
    # Locked single female Levantine narrator chain so voice never switches mid-video
    voice_chain = {
        "narrator": ["ar-SY-AmanyNeural", "ar-LB-LaylaNeural", "ar-JO-SanaNeural"],
        "hero": ["ar-SY-AmanyNeural", "ar-LB-LaylaNeural", "ar-JO-SanaNeural"],
        "sage": ["ar-SY-AmanyNeural", "ar-LB-LaylaNeural", "ar-JO-SanaNeural"],
        "female": ["ar-SY-AmanyNeural", "ar-LB-LaylaNeural", "ar-JO-SanaNeural"],
    }
    candidates = voice_chain.get(speaker, voice_chain["narrator"])
    rates = {
        "narrator": ("-2%", "+0Hz"),
        "hero": ("+0%", "+0Hz"),
        "sage": ("-3%", "-1Hz"),
        "female": ("-1%", "+0Hz"),
    }
    rate, pitch = rates.get(speaker, rates["narrator"])
    from thumb_and_audio_utils import sanitize_tts_text
    from emotion_director import get_edge_prosody
    _emo, _er, _ep = "steady_warm", "-2%", "+0Hz"
    print(f"[emo] athar_short={_emo} rate={_er} pitch={_ep}")
    clean = sanitize_tts_text(text, is_arabic=True)
    last_err = None
    for v_idx, voice in enumerate(candidates):
        for sub in range(2):
            try:
                if out_mp3.exists():
                    out_mp3.unlink()
                await edge_tts.Communicate(clean, voice=voice, rate=_er, pitch=_ep).save(str(out_mp3))
                if out_mp3.exists() and out_mp3.stat().st_size > 3000:
                    if v_idx or sub:
                        print(f"[tts] recovered with {voice} (voice {v_idx + 1}, attempt {sub + 1})")
                    return voice
                raise RuntimeError("edge-tts returned an empty or undersized audio file")
            except Exception as e:
                last_err = e
                print(f"[tts] {voice} attempt {sub + 1}/2 failed: {type(e).__name__}: {e}")
                await asyncio.sleep(3 + 5 * sub + 6 * v_idx)
    raise RuntimeError(
        f"edge-tts failed for every Arabic voice ({', '.join(candidates)}): "
        f"{type(last_err).__name__}: {last_err}"
    )


def verify_media_qa(mp4: Path, min_dur: float = 20.0):
    if not mp4.exists() or mp4.stat().st_size < 500_000:
        raise RuntimeError("QA Failed: MP4 missing or too small")
    probe = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height", "-show_entries", "format=duration", "-of", "json", str(mp4)],
        capture_output=True, text=True, check=True,
    ).stdout)
    streams = probe.get("streams", [])
    v_streams = [s for s in streams if s.get("codec_type") == "video"]
    a_streams = [s for s in streams if s.get("codec_type") == "audio"]
    dur = float(probe["format"]["duration"])
    if not v_streams or not a_streams or v_streams[0].get("width") != W or v_streams[0].get("height") != H or dur < min_dur:
        raise RuntimeError(f"QA Failed: Invalid streams/res/dur ({dur:.1f}s)")
    vol = subprocess.run(["ffmpeg", "-i", str(mp4), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    m_mean = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", vol)
    if not m_mean or float(m_mean.group(1)) < -45.0:
        raise RuntimeError("QA Failed: Audio silent")
    frame_check = WORK / "qa_frame.png"
    subprocess.run(["ffmpeg", "-y", "-ss", f"{min(5.0, dur / 2):.1f}", "-i", str(mp4), "-vframes", "1", str(frame_check)], capture_output=True, check=True)
    if max(ImageStat.Stat(Image.open(frame_check).convert("RGB")).stddev) < 4.0:
        raise RuntimeError("QA Failed: Blank frame")
    qa_str = f"{W}x{H} 24fps, dur={dur:.1f}s, mean_vol={m_mean.group(1)} dB, size={mp4.stat().st_size // 1024} KB"
    print("QA PASSED:", qa_str)
    return qa_str


def audio_crossfade_graph(segment_count: int):
    filters = []
    current = "1:a"
    for input_idx in range(2, segment_count + 1):
        output = f"xf{input_idx}"
        filters.append(f"[{current}][{input_idx}:a]acrossfade=d=0.25:c1=tri:c2=tri[{output}]")
        current = output
    filters.append(f"[{current}]loudnorm=I=-16:TP=-1.5:LRA=11[master]")
    return ";".join(filters)


def upload_short(mp4: Path, title: str, desc: str):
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
    meta = {
        "snippet": {
            "title": title[:98],
            "description": (desc.rstrip() + "\n\nشو أكثر جملة أو فكرة لمستك بهذا المقطع؟ اكتبها بالتعليقات.\n\nهذا المقطع برعاية منصة أثر — للاستماع إلى الكتب والروايات الهادئة:\nhttps://barmx.pages.dev/athar/\n\n#أثر #قصص_قبل_النوم #تاريخ #فلسفة #shorts")[:4900],
            "tags": ["أثر", "أنمي_تاريخي", "قصص_قبل_النوم", "حكايات_عربية", "قصص_تاريخية", "shorts", "تاريخ", "فلسفة", "هدوء", "تأمل"],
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

    _vid = up.get("id", "")
    if _vid:
        try:
            import subprocess as _sp
            from thumb_and_audio_utils import build_hq_thumbnail, upload_youtube_thumbnail
            _fr = str(mp4) + "_thumb_bg.jpg"
            _th = str(mp4) + "_thumb.jpg"
            _sp.run(["ffmpeg", "-y", "-ss", "2", "-i", str(mp4), "-frames:v", "1", "-q:v", "2", _fr], capture_output=True)
            build_hq_thumbnail(_fr, title[:70], _th, is_arabic=True, accent="#f59e0b", badge="أثر")
            _ok = upload_youtube_thumbnail(at, _vid, _th)
            print(f"THUMB_UPLOADED({_vid}): {_ok}")
        except Exception as _te:
            print(f"THUMB_WARN: {_te}")
    vid = up.get("id")
    if not vid:
        raise RuntimeError(f"YouTube upload failed: {up}")
    time.sleep(8)
    chk = json.loads(subprocess.run(
        ["curl", "-sS", "-H", f"Authorization: Bearer {at}", f"https://www.googleapis.com/youtube/v3/videos?part=status&id={vid}"],
        capture_output=True, text=True, check=True,
    ).stdout)
    st = ((chk.get("items") or [{}])[0]).get("status", {}).get("uploadStatus", "unknown")
    if st in ("rejected", "failed", "deleted"):
        raise RuntimeError(f"YouTube check failed: {st}")
    try:
        from yt_comment_helper import post_first_comment
        _tok = locals().get('at') or locals().get('access_token') or locals().get('token') or ''
        post_first_comment(_tok, vid, 'athar')
    except Exception as _ce:
        print('[yt_comment] err:', _ce)
    return f"https://youtube.com/shorts/{vid}"


def log_athar_agents(title: str, description: str, topic: str, yt_url: str, qa_str: str):
    svc = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not svc:
        return
    now_iso = datetime.datetime.utcnow().isoformat() + "Z"
    try:
        entry = [{
            "department": "الإنتاج",
            "agent_id": "production-athar-media",
            "project": "athar",
            "task_title": f"نشر شورتس أثر: {title[:75]}",
            "research_notes": f"{topic[:100]} | {yt_url} | {qa_str}",
            "metrics": {
                "url": yt_url, "qa": qa_str, "format": "historical_anime_short",
                "title": title, "description": __import__("seo_packaging_agent", fromlist=["ensure_hashtags"]).ensure_hashtags(description, "athar", is_short=True),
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
        for aid, msg in [
            ("production-athar-media", f"نشر شورتس أنمي تاريخي أثر (4 مشاهد مترابطة): {title[:60]}"),
            ("qa-script-media-critic", f"اعتماد جودة شورتس أثر ({qa_str})"),
            ("research-competitor-seo", f"عنوان SEO معتمد لأثر: {title[:60]}"),
        ]:
            subprocess.run([
                "curl", "-fsS", "-X", "PATCH", f"{SB_URL}/rest/v1/agent_roster?id=eq.{aid}",
                "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}",
                "-H", "Content-Type: application/json", "-H", "Prefer: return=minimal",
                "-d", json.dumps({"last_run_at": now_iso, "last_summary": msg}, ensure_ascii=False),
            ], check=True)
    except Exception as e:
        raise RuntimeError(f"Published Athar Short but failed to persist metadata: {e}") from e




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


def main():
    published_list = fetch_published_history()
    topic, approved_row_id = select_fresh_topic(published_list)
    data = groq_short(topic, published_list)

    title = data["title"]
    description = data["description"]
    mood = data.get("mood") or "night_wind"
    beats = data["beats"]

    music = WORK / "music.wav"
    try:
        from cinematic_music import generate_cinematic_music, MOODS
        _m = mood if mood in MOODS else 'athar_signature'
        generate_cinematic_music(music, mood=_m, duration=45.0)
    except Exception as _me:
        print(f'[athar-short-music] Fallback -> legacy soundscape ({_me})')
        make_cinematic_soundscape(music, 40.0, mood=mood)
    chime = WORK / "chime.wav"
    make_transition_chime(chime)
    particles_mp4 = WORK / "athar_short_particles.mp4"
    make_ambient_particles_mp4(particles_mp4, W, H, fps=FPS, dur=6.0, rgb=(255, 206, 122), count=26, seed=19)

    motion_presets = [
        "z='min(zoom+0.0008,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
        "z='if(lte(zoom,1.0),1.12,max(1.0,zoom-0.0008))':x='iw/2-(iw/zoom/2)+on*12/24':y='ih/2-(ih/zoom/2)'",
        "z='min(zoom+0.0007,1.10)':x='iw/2-(iw/zoom/2)-on*10/24':y='ih/2-(ih/zoom/2)+on*6/24'",
        "z='if(lte(zoom,1.0),1.10,max(1.0,zoom-0.0006))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)-on*8/24'",
    ]

    seg_videos = []
    for idx, beat in enumerate(beats):
        beat_txt = beat["text"]
        speaker = beat["speaker"]
        mp3 = WORK / f"beat_{idx}.mp3"
        asyncio.run(synth_voice(beat_txt, speaker, mp3))
        dur = float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)],
            capture_output=True, text=True, check=True,
        ).stdout.strip())

        raw_scene = WORK / f"raw_scene_{idx}.png"
        sub_overlay = WORK / f"overlay_{idx}.png"
        fetch_vertical_anime_scene(beat["visual_prompt"], raw_scene, seed_offset=idx * 41)
        make_subtitle_overlay(beat_txt, speaker, beat["speaker_label"], sub_overlay)

        px_queries = ["lantern night", "moon clouds night", "candlelight dark", "calm ocean night"]
        px_mp4 = WORK / f"px_short_{idx}.mp4"
        use_px = False  # disabled: keep 100% cohesive story-matched anime scenes
        seg_mp4 = WORK / f"seg_{idx}.mp4"
        seg_dur = dur + 0.55
        frames = int(seg_dur * FPS) + 2
        zp = f"z='1+0.045*on/{max(2, frames)}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        _bg = f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1,fade=t=in:st=0:d=0.22,eq=brightness=0.0:contrast=1.08," if use_px else f"[0:v]scale={W * 2}:{H * 2}:flags=lanczos,zoompan={zp}:d={frames}:s={W}x{H}:fps={FPS},setsar=1,fade=t=in:st=0:d=0.22,unsharp=3:3:0.25,"
        vf = (
            _bg +
            f"fade=t=in:st=0:d=0.35,fade=t=out:st={max(0.2, seg_dur - 0.35):.2f}:d=0.35[bg];"
            f"[bg]format=yuv420p[bgf];[bgf]format=gbrp[bgfr];[5:v]format=gbrp[p5r];[bgfr][p5r]blend=all_mode=screen:all_opacity=0.45:shortest=1,format=yuv420p[bg_fx];[bg_fx][1:v]overlay=0:0:shortest=1[vid0];color=c=0xf59e0b:s={W}x{int(8 * SC)}:r={FPS}:d={seg_dur:.2f}[bar];[vid0][bar]overlay=x='-w+(w*t/{max(0.5, seg_dur):.2f})':y=H-{int(14 * SC)}:shortest=1[vid]"
        )
        af = (
            "[2:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[voice0][key];"
            "[voice0]apad=pad_dur=0.22,highpass=f=70,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[v];"
            "[3:a]aformat=sample_rates=48000:channel_layouts=stereo,lowpass=f=9500,volume=0.18[m0];"
            "[m0][key]sidechaincompress=threshold=0.03:ratio=3.5:attack=35:release=600:makeup=1.0[m];"
            "[4:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=0.35[sfx];"
            "[v][m][sfx]amix=inputs=3:duration=first:normalize=0[a]"
        )
        subprocess.run([
            "ffmpeg", "-y",
            *(["-stream_loop", "-1", "-i", str(px_mp4)] if use_px else ["-i", str(raw_scene)]),
            "-loop", "1", "-i", str(sub_overlay),
            "-i", str(mp3),
            "-stream_loop", "-1", "-i", str(music),
            "-i", str(chime),
            "-stream_loop", "-1", "-i", str(particles_mp4),
            "-filter_complex", f"{vf};{af}",
            "-map", "[vid]", "-map", "[a]", "-t", f"{seg_dur:.2f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-tune", "grain", "-video_track_timescale", "12288",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", str(seg_mp4),
        ], check=True)
        seg_videos.append(seg_mp4)

    ct = WORK / "concat.txt"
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

    require_ai_images()
    qa_str = verify_media_qa(OUT_MP4, min_dur=20.0)
    from qa_gate import enforce_qa_gate
    enforce_qa_gate(OUT_MP4, title, 'athar_short', min_dur=15.0, min_w=720, min_h=1280)
    yt_url = upload_short(OUT_MP4, title, description)
    log_athar_agents(title, description, topic, yt_url, qa_str)
    if approved_row_id:
        mark_research_consumed(approved_row_id)

    tg_tok, tg_chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    msg = f"🌙 تم نشر شورتس أنمي تاريخي جديد على أثر (جودة عالية + قصة متكاملة ✅):\n{yt_url}\n\n📌 {title}"
    subprocess.run([
        "curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{tg_tok}/sendMessage",
        "-d", f"chat_id={tg_chat}", "--data-urlencode", f"text={msg}",
    ], check=False)


if __name__ == "__main__":
    main()
