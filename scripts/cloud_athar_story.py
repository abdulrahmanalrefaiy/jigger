#!/usr/bin/env python3
"""
Athar (أثر) V4 — Cinematic Arabic Bedtime Story Generator (1920x1080 Full HD)
- Clear, warm, human-sounding Arabic storytelling (no AI clichés, no garbled dialect)
- Uniform 44.1kHz stereo AAC + uniform SAR/FPS/timebase across all chapters & outro (fixes broken concat!)
- Strict Pre-Publish QA Gate (ffprobe streams, audio volumedetect, frame stddev, YouTube uploadStatus)
"""
import asyncio, datetime, json, math, os, random, re, struct, subprocess, time, urllib.parse, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat, features

W, H, FPS = 1920, 1080, 15
WORK = Path("/tmp/athar_cloud_story")
WORK.mkdir(parents=True, exist_ok=True)
OUT_MP4 = WORK / "athar_v4_story.mp4"

BANNED_AI_PHRASES = [
    "دعونا نغوص", "في خضم", "في نهاية المطاف", "تجدر الإشارة",
    "رحلة عبر الزمن", "تُنسج خيوط", "عالمٍ يتسارع", "عالم يتسارع",
    "لا يمكن إنكار", "بلا شك", "في هذا السياق", "يُعدّ هذا",
]

SIGNATURE_OUTRO = (
    "في أثر، لا نروي الحكايات لنملأ الصمت، بل لنفتح فيه باباً هادئاً نحو النوم العميق. "
    "إن تركت هذه الحكاية أثراً في ليلك، شاركنا في التعليقات ما بقي في ذهنك قبل أن تغمض عينيك."
)

PILLAR_QUEUE = [
    {
        "pillar": "أساطير قديمة برؤية إنسانية",
        "title": "أجنحة من شمع: لماذا يسقط الحالمون حين يقتربون من الشمس؟ | قصة إيكاروس قبل النوم",
        "topic": "أسطورة إيكاروس وديدالوس في متاهة كريت، التحليق فوق البحر، والحدود الخفية بين الطموح والهلاك.",
    },
    {
        "pillar": "الأدب العالمي والسرد النفسي",
        "title": "الرجل الذي خاف من كل شيء... فكتب ما لم يجرؤ أحد على قوله | حكاية كافكا لنوم عميق",
        "topic": "الحكاية النفسية والإنسانية لفرانز كافكا في شوارع براغ الليلية، رسائله، وبحثه عن الأمان الداخلي عبر الكتابة.",
    },
    {
        "pillar": "فلسفة وتساؤلات وجودية",
        "title": "لماذا ننسى ما نحب ونذكر ما يؤلمنا؟ رحلة هادئة في فلسفة النسيان قبل النوم",
        "topic": "رحلة فلسفية وتأملية عميقة حول الذاكرة والنسيان، وكيف يرتب العقل ذكرياتنا ليلاً.",
    },
    {
        "pillar": "التاريخ والفكر",
        "title": "ليلة احترقت فيها ذاكرة العالم: ماذا ضاع للأبد في مكتبة الإسكندرية؟ | قصة قبل النوم",
        "topic": "رحلة تاريخية تأملية داخل أروقة مكتبة الإسكندرية القديمة، اللفائف المفقودة، وقيمة المعرفة.",
    },
]


def clean_spoken_arabic(text: str) -> str:
    text = re.sub(r"[*_#`\[\]()\"«»]", " ", text)
    text = re.sub(r"[A-Za-z]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def groq_chat(messages):
    key = os.environ["GROQ_API_KEY"]
    for model in ("openai/gpt-oss-120b", "llama-3.1-8b-instant"):
        payload = {
            "model": model,
            "messages": messages,
            "temperature": 0.72,
            "response_format": {"type": "json_object"},
        }
        r = subprocess.run(
            ["curl", "-sS", "-X", "POST", "https://api.groq.com/openai/v1/chat/completions",
             "-H", f"Authorization: Bearer {key}", "-H", "Content-Type: application/json", "-d", json.dumps(payload)],
            capture_output=True, text=True, check=True,
        )
        raw = json.loads(r.stdout)
        if "choices" in raw:
            return json.loads(raw["choices"][0]["message"]["content"])
        print(f"Groq fallback from {model}:", raw)
    raise RuntimeError("All Groq models failed")


def build_clear_story(ep):
    sys_msg = (
        "أنت راوي قصص إنساني دافئ لقناة «أثر». تكتب بأسلوب عربي فصيح معاصر وبسيط جداً، "
        "قريب من القلب والحديث الهادئ، بجمل قصيرة وموزونة، وبتشكيل خفيف على الكلمات الملتبسة لضمان وضوح النطق الصوتي. "
        "تجنب تماماً العامية المكسّرة التي تشوّه النطق، وتجنب كلياً عبارات الذكاء الاصطناعي المستهلكة مثل "
        "(دعونا نغوص، في خضم، في نهاية المطاف، تجدر الإشارة، رحلة عبر الزمن، تُنسج خيوط). أعد JSON فقط."
    )
    p1 = groq_chat([
        {"role": "system", "content": sys_msg},
        {"role": "user", "content": f"""اكتب النصف الأول من حلقة صوتية هادئة قبل النوم (حوالي 900 كلمة) حول:
الموضوع: {ep['topic']}
العنوان: {ep['title']}

شروط السرد:
- لغة عربية واضحة وسلسة ودافئة يفهمها الجميع بسهولة، بجمل قصيرة مع فواصل (، و ... و .) لوقفات النفس الطبيعية.
- أضف لكل فصل `visual_prompt` بالإنجليزية يصف مشهداً سينمائياً ليلياً هادئاً يناسب أحداث الفصل.

أعد JSON فقط:
{{
  "description": "وصف دافئ وواضح للحلقة",
  "chapters": [
    {{"heading": "المدخل: لحظة هدوء", "text": "...", "visual_prompt": "cinematic peaceful night sky over ancient sea, warm moonlight, oil painting style, soft atmospheric mist, no text"}},
    {{"heading": "الفصل الأول: البداية", "text": "...", "visual_prompt": "..."}},
    {{"heading": "الفصل الثاني: الحكاية تتعمق", "text": "...", "visual_prompt": "..."}},
    {{"heading": "الفصل الثالث: قلب القصة", "text": "...", "visual_prompt": "..."}}
  ]
}}"""},
    ])
    p2 = groq_chat([
        {"role": "system", "content": sys_msg},
        {"role": "user", "content": f"""أكمل النصف الثاني من نفس الحلقة حول: {ep['topic']} (حوالي 900 كلمة إضافية) بنفس الأسلوب العربي السلس والهادئ، مع `visual_prompt` بالإنجليزية لكل فصل.
أعد JSON فقط:
{{
  "chapters": [
    {{"heading": "الفصل الرابع: المعنى الخفي", "text": "...", "visual_prompt": "..."}},
    {{"heading": "الفصل الخامس: ما الذي يبقى معنا؟", "text": "...", "visual_prompt": "..."}},
    {{"heading": "الفصل السادس: السكون", "text": "...", "visual_prompt": "..."}},
    {{"heading": "خاتمة قبل النوم", "text": "كلمات مطمئنة وناعمة تودع المستمع لنوم عميق وتختم بعبارة: تصبحون على سكينة وهدوء.", "visual_prompt": "cozy quiet bedroom window at night with soft moonlight and distant stars, peaceful oil painting, no text"}}
  ]
}}"""},
    ])
    chapters = []
    for ch in p1.get("chapters", []) + p2.get("chapters", []):
        txt = clean_spoken_arabic(ch.get("text", ""))
        for b in BANNED_AI_PHRASES:
            txt = txt.replace(b, "")
        if len(txt.split()) >= 15:
            ch["text"] = txt
            chapters.append(ch)
    return ep["title"], clean_spoken_arabic(p1.get("description", "")), chapters


def make_harmonious_music(path: Path, dur: float):
    sr = 44100
    chords = [
        [220.00, 261.63, 329.63, 493.88],
        [174.61, 220.00, 261.63, 329.63],
        [130.81, 196.00, 246.94, 329.63],
        [196.00, 246.94, 293.66, 329.63],
    ]
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        frames = bytearray()
        for i in range(int(sr * dur)):
            t = i / sr
            chord = chords[int(t / 6.0) % 4]
            lt = t % 6.0
            env = math.sin(min(1.0, lt / 1.2) * math.pi / 2) * math.exp(-lt * 0.22)
            pad = sum(math.sin(2 * math.pi * f * t) * 0.14 + math.sin(2 * math.pi * f * 2 * t) * 0.03 for f in chord)
            bass = math.sin(2 * math.pi * (chord[0] * 0.5) * t) * 0.11
            rain = (random.random() * 2 - 1) * 0.012
            s = max(-0.92, min(0.92, (pad * env + bass * env + rain) * 0.85))
            frames += struct.pack("<h", int(s * 32767))
        wf.writeframes(frames)


def fetch_scene_image(prompt: str, idx: int, out_png: Path):
    full_prompt = f"{prompt}, cinematic atmospheric lighting, deep night palette, ultra detailed, 16:9 widescreen, no text, no watermark"
    url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(full_prompt)}?width=1920&height=1080&nologo=true&seed={1000 + idx * 77}"
    for _ in range(2):
        try:
            r = subprocess.run(["curl", "-sL", "--max-time", "45", "-o", str(out_png), "-w", "%{http_code}", url], capture_output=True, text=True)
            if r.stdout.strip() == "200" and out_png.exists() and out_png.stat().st_size > 30000:
                im = Image.open(out_png).convert("RGB").resize((W, H))
                if max(ImageStat.Stat(im).stddev) > 8.0:
                    im.save(out_png)
                    return
        except Exception:
            pass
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


async def synth_clear_tts(text: str, out_mp3: Path):
    import edge_tts
    for voice in ("ar-LB-RamiNeural", "ar-SA-HamedNeural", "ar-SY-LaithNeural"):
        try:
            await edge_tts.Communicate(text, voice=voice, rate="-6%", pitch="-1Hz").save(str(out_mp3))
            if out_mp3.exists() and out_mp3.stat().st_size > 3000:
                return voice
        except Exception as e:
            print("Voice fallback:", voice, e)
    raise RuntimeError("All Arabic TTS voices failed")


async def build_chapters_media(chapters):
    seg_videos, timestamps, cur_t = [], [], 0.0
    music = WORK / "harmonious_night.wav"
    make_harmonious_music(music, 48.0)

    for idx, ch in enumerate(chapters):
        mp3 = WORK / f"ch_{idx}.mp3"
        used_voice = await synth_clear_tts(ch["text"], mp3)
        dur = float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)],
            capture_output=True, text=True, check=True,
        ).stdout.strip())
        timestamps.append(f"{fmt_ts(cur_t)} {ch['heading']}")

        scene_png = WORK / f"scene_{idx}.png"
        fetch_scene_image(ch.get("visual_prompt", "calm starry night over sea, oil painting"), idx, scene_png)

        seg_mp4 = WORK / f"seg_{idx}.mp4"
        seg_dur = dur + 1.5
        frames = int(seg_dur * FPS)
        vf = (
            f"scale=2112:1188,"
            f"zoompan=z='min(zoom+0.00035,1.08)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},"
            f"setsar=1,fade=t=in:st=0:d=1.0,fade=t=out:st={max(0.5, seg_dur - 1.0):.2f}:d=1.0"
        )
        af = (
            "[1:a]aformat=sample_rates=44100:channel_layouts=stereo,apad=pad_dur=2.0,volume=1.0[v];"
            "[2:a]aformat=sample_rates=44100:channel_layouts=stereo,lowpass=f=2400,volume=0.30[m];"
            "[v][m]amix=inputs=2:duration=first:normalize=0[a]"
        )
        subprocess.run([
            "ffmpeg", "-y", "-loop", "1", "-i", str(scene_png),
            "-i", str(mp3), "-stream_loop", "-1", "-i", str(music),
            "-filter_complex", f"[0:v]{vf}[vid];{af}",
            "-map", "[vid]", "-map", "[a]", "-t", f"{seg_dur:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-video_track_timescale", "15360",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", str(seg_mp4),
        ], check=True)
        seg_videos.append(seg_mp4)
        cur_t += seg_dur
        print(f"Chapter {idx+1}/{len(chapters)} rendered ({used_voice}, {seg_dur:.1f}s)")

    outro_png = WORK / f"scene_{len(chapters)-1}.png"
    outro_mp4 = WORK / "seg_outro.mp4"
    outro_dur = 180.0
    outro_frames = int(outro_dur * FPS)
    timestamps.append(f"{fmt_ts(cur_t)} موسيقى هادئة للنوم العميق")
    outro_vf = (
        f"scale=2112:1188,"
        f"zoompan=z='min(zoom+0.0001,1.05)':d={outro_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},"
        f"setsar=1,fade=t=in:st=0:d=1.5,fade=t=out:st=170:d=10"
    )
    outro_af = "aformat=sample_rates=44100:channel_layouts=stereo,lowpass=f=2200,volume=0.34,afade=t=out:st=168:d=12"
    subprocess.run([
        "ffmpeg", "-y", "-loop", "1", "-i", str(outro_png),
        "-stream_loop", "-1", "-i", str(music),
        "-vf", outro_vf, "-af", outro_af, "-t", f"{outro_dur:.2f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-video_track_timescale", "15360",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", str(outro_mp4),
    ], check=True)
    seg_videos.append(outro_mp4)

    ct = WORK / "concat_vid.txt"
    ct.write_text("\n".join(f"file '{v}'" for v in seg_videos))
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(ct), "-c", "copy", "-movflags", "+faststart", str(OUT_MP4)], check=True)
    return timestamps, cur_t + outro_dur


def verify_media_qa(mp4: Path, min_dur: float = 240.0):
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
    if not v_streams or not a_streams:
        raise RuntimeError("QA Failed: Missing video or audio stream")
    if v_streams[0].get("width") != W or v_streams[0].get("height") != H:
        raise RuntimeError(f"QA Failed: Wrong resolution {v_streams[0].get('width')}x{v_streams[0].get('height')}")
    if dur < min_dur:
        raise RuntimeError(f"QA Failed: Duration too short ({dur:.1f}s)")

    vol = subprocess.run(["ffmpeg", "-i", str(mp4), "-t", "60", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    m_mean = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", vol)
    if not m_mean or float(m_mean.group(1)) < -45.0:
        raise RuntimeError(f"QA Failed: Audio silent or too quiet ({m_mean.group(1) if m_mean else 'N/A'} dB)")

    frame_check = WORK / "qa_frame.png"
    subprocess.run(["ffmpeg", "-y", "-ss", "10", "-i", str(mp4), "-vframes", "1", str(frame_check)], capture_output=True, check=True)
    im = Image.open(frame_check).convert("RGB")
    if max(ImageStat.Stat(im).stddev) < 4.0:
        raise RuntimeError("QA Failed: Video frame is blank/black")
    print(f"QA PASSED: {W}x{H}, dur={dur:.1f}s, mean_vol={m_mean.group(1)} dB, size={mp4.stat().st_size//1024} KB")



def create_and_upload_thumbnail(at: str, vid: str, scene_png: Path, title: str):
    has_raqm = features.check("raqm")
    raw_t = title.split("|")[0].strip()[:48]
    if has_raqm:
        shaped = raw_t
        dir_kw = {"direction": "rtl"}
    else:
        try:
            import arabic_reshaper
            from bidi.algorithm import get_display
            shaped = get_display(arabic_reshaper.reshape(raw_t))
        except Exception:
            shaped = raw_t
        dir_kw = {}
    try:
        im = Image.open(scene_png).convert("RGBA").resize((1280, 720))
        ov = Image.new("RGBA", (1280, 720), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        d.rectangle((0, 0, 1280, 720), fill=(8, 12, 24, 110))
        d.rectangle((60, 470, 1220, 660), fill=(10, 14, 28, 190))
        font_p = "/usr/share/fonts/truetype/hosny-amiri/Amiri-Bold.ttf"
        if not os.path.exists(font_p):
            font_p = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        f_t = ImageFont.truetype(font_p, 48)
        for sz in range(52, 26, -2):
            f_t = ImageFont.truetype(font_p, sz)
            bb = d.textbbox((0, 0), shaped, font=f_t, **dir_kw)
            if (bb[2] - bb[0]) <= 1080:
                break
        d.text((640 - (bb[2] - bb[0]) // 2, 530), shaped, font=f_t, fill=(248, 224, 160, 255), **dir_kw)
        thumb_jpg = WORK / "thumb.jpg"
        Image.alpha_composite(im, ov).convert("RGB").save(thumb_jpg, quality=92)
        subprocess.run([
            "curl", "-sS", "-X", "POST", f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
            "-H", f"Authorization: Bearer {at}", "-H", "Content-Type: image/jpeg", "--data-binary", f"@{thumb_jpg}"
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
    at = json.loads(subprocess.run(
        ["curl", "-sS", "-X", "POST", "https://oauth2.googleapis.com/token", "-H", "Content-Type: application/x-www-form-urlencoded", "-d", data],
        capture_output=True, text=True, check=True,
    ).stdout)["access_token"]
    prev_ep = PILLAR_QUEUE[(datetime.datetime.utcnow().timetuple().tm_yday - 1) % len(PILLAR_QUEUE)]
    thread_note = f"\n\n🔗 خيط الحكاية المتصل: إذا أعجبتك هذه الرحلة، استمع أيضاً إلى الحلقة السابقة: {prev_ep['title']}"
    full_desc = desc + thread_note + "\n\n" + SIGNATURE_OUTRO + "\n\nفصول الحلقة:\n" + "\n".join(timestamps) + "\n\n#أثر #قصص_قبل_النوم #فلسفة #أساطير #نوم_عميق"
    meta = {
        "snippet": {
            "title": title[:98],
            "description": full_desc[:4900],
            "tags": ["أثر", "قصص_قبل_النوم", "فلسفة", "أساطير", "كافكا", "نوم_عميق"],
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
    create_and_upload_thumbnail(at, vid, WORK / "scene_0.png", title)
    print("YouTube upload verified:", vid, "uploadStatus=", st)
    return f"https://youtu.be/{vid}"



def fetch_approved_topic(default_ep):
    svc = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not svc:
        return default_ep
    try:
        r = subprocess.run([
            "curl", "-sS",
            "https://gwhwevsjfrqewvoeaquz.supabase.co/rest/v1/production_ledger?project=eq.athar&department=eq.%D8%A7%D9%84%D8%A3%D8%A8%D8%AD%D8%A7%D8%AB&status=eq.approved&order=id.desc&limit=1",
            "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}"
        ], capture_output=True, text=True, check=True)
        rows = json.loads(r.stdout)
        if isinstance(rows, list) and rows and rows[0].get("research_notes"):
            ep = dict(default_ep)
            ep["topic"] = rows[0]["research_notes"][:180]
            return ep
    except Exception:
        pass
    return default_ep

def main():
    day_idx = datetime.datetime.utcnow().timetuple().tm_yday
    ep = fetch_approved_topic(PILLAR_QUEUE[day_idx % len(PILLAR_QUEUE)])
    title, desc, chapters = build_clear_story(ep)
    timestamps, total_sec = asyncio.run(build_chapters_media(chapters))
    verify_media_qa(OUT_MP4, min_dur=240.0)
    yt_url = upload_athar(OUT_MP4, title, desc, timestamps)
    mins = int(total_sec // 60)
    tg_tok, tg_chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    subprocess.run([
        "curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{tg_tok}/sendMessage",
        "-d", f"chat_id={tg_chat}",
        "-d", f"text=🌙 تم نشر حلقة أثر الجديدة (صوت واضح + تدقيق جودة كامل ✅ · {mins} دقيقة):\n{yt_url}\n\n📌 {title}",
    ], check=True)


if __name__ == "__main__":
    main()
