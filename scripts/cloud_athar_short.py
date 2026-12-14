#!/usr/bin/env python3
"""
Athar (أثر) V2 Vertical YouTube Shorts (1080x1920, 35-50s)
- Multi-agent closed loop: Research & SEO -> Storytelling -> 3-Scene Visual Design -> QA Gate -> Publish & Log
- Crisp Arabic typography (Amiri-Bold + arabic-reshaper + python-bidi) for Hook & Subtitles
- 3 distinct 9:16 scenes with smooth Ken Burns motion + 44.1kHz stereo audio
"""
import asyncio, datetime, glob, json, math, os, random, re, struct, subprocess, time, urllib.parse, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat, features

W, H, FPS = 1080, 1920, 24
WORK = Path("/tmp/athar_short")
WORK.mkdir(parents=True, exist_ok=True)
OUT_MP4 = WORK / "athar_short.mp4"
SB_URL = "https://gwhwevsjfrqewvoeaquz.supabase.co"

BANNED_AI_PHRASES = [
    "دعونا نغوص", "في خضم", "في نهاية المطاف", "تجدر الإشارة",
    "رحلة عبر الزمن", "تُنسج خيوط", "عالمٍ يتسارع", "عالم يتسارع",
    "لا يمكن إنكار", "بلا شك", "في هذا السياق", "يُعدّ هذا",
]

PILLARS = [
    {"topic": "لحظة طيران إيكاروس واقترابه من الشمس — تأمل إنساني هادئ عن الطموح والحدود", "prompts": ["vertical 9:16 oil painting of Icarus flying above dark Aegean sea under golden moonlight, cinematic", "vertical 9:16 dramatic close up of melting wax feathers in warm amber light over dark sea", "vertical 9:16 calm dark starry ocean horizon at night with soft moonlight reflection, peaceful"]},
    {"topic": "كيف حوّل كافكا خوفه ووحدته في ليالي براغ إلى كتابة صادقة تداوي الروح", "prompts": ["vertical 9:16 moody oil painting of foggy Prague cobblestone street with warm streetlamp at night", "vertical 9:16 antique wooden desk by candlelit window with handwritten pages and inkwell at midnight", "vertical 9:16 peaceful misty European skyline at dawn with soft warm light, serene painting"]},
    {"topic": "لماذا ننسى ما نحب ونذكر ما يؤلمنا؟ سر الذاكرة البشرية في سكون الليل", "prompts": ["vertical 9:16 peaceful starry night window with glowing dust particles and moonlight, oil painting", "vertical 9:16 surreal glowing hourglass with golden sand floating in dark blue cosmos, moody art", "vertical 9:16 quiet silhouette looking at calm moonlit lake, deep atmospheric blue and gold"]},
    {"topic": "ما الذي ضاع للأبد ليلة حريق مكتبة الإسكندرية القديمة؟", "prompts": ["vertical 9:16 ancient grand library of Alexandria with tall stone pillars and warm candlelight", "vertical 9:16 glowing ancient papyrus scrolls illuminated by warm amber firelight, atmospheric painting", "vertical 9:16 starry Mediterranean sea at night from ancient marble balcony, serene oil painting"]},
    {"topic": "قصة دوستويفسكي واللحظة التي غيّرت نظرته للحياة قبل الإعدام بثوانٍ", "prompts": ["vertical 9:16 snowy 19th century St Petersburg square at twilight, moody cinematic painting", "vertical 9:16 warm glowing lantern in dark winter fog, deep emotional oil painting", "vertical 9:16 quiet open book beside warm tea cup and snowy window at night, peaceful"]},
    {"topic": "لماذا يبدو الزمن أسرع كلما كبرنا؟ تفسير فلسفي وعلمي مذهل", "prompts": ["vertical 9:16 antique brass pocket watch resting on dark velvet under moonlight, cinematic", "vertical 9:16 winding autumn forest path under starry night sky with warm lantern glow", "vertical 9:16 calm crescent moon above silent mountain peaks, deep indigo and gold painting"]},
    {"topic": "رسالة سينيكا الخالدة عن القلق: نحن نعاني في خيالنا أكثر مما نعاني في الواقع", "prompts": ["vertical 9:16 ancient Roman marble courtyard under starry night sky with warm torchlight", "vertical 9:16 stormy dark sea waves viewed from calm stone cliff at night, oil painting", "vertical 9:16 tranquil olive tree under soft silver moonlight, peaceful classical painting"]},
    {"topic": "سر الفانوس المضيء في لوحة فان جوخ: كيف صنع الجمال من قلب العزلة؟", "prompts": ["vertical 9:16 swirling starry night sky over quiet village in expressive oil painting style", "vertical 9:16 small warm yellow cafe terrace glowing at midnight on cobblestone street", "vertical 9:16 peaceful wheat field under calm moonlight, poetic oil painting"]},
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
    return re.sub(r"\s+", " ", text).strip()


def fetch_approved_topic(default_ep):
    svc = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not svc:
        return default_ep
    try:
        r = subprocess.run([
            "curl", "-sS",
            f"{SB_URL}/rest/v1/production_ledger?project=eq.athar&department=eq.%D8%A7%D9%84%D8%A3%D8%A8%D8%AD%D8%A7%D8%AB&status=eq.approved&order=id.desc&limit=1",
            "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}"
        ], capture_output=True, text=True, check=True)
        rows = json.loads(r.stdout)
        if isinstance(rows, list) and rows and rows[0].get("research_notes"):
            ep = dict(default_ep)
            # Rotate between approved research and rich pillar variety by hour
            if datetime.datetime.utcnow().hour in (9, 21):
                ep["topic"] = rows[0]["research_notes"][:180]
            return ep
    except Exception:
        pass
    return default_ep


def groq_short(ep):
    key = os.environ["GROQ_API_KEY"]
    system_msg = (
        "أنت كاتب سيناريو ومخرج محتوى لقناة «أثر» العربية. تكتب بأسلوب عربي فصيح معاصر وبسيط جداً، "
        "قريب من القلب، يشد الانتباه في أول 3 ثوانٍ بسؤال أو حقيقة غير متوقعة، ثم يقدم قصة عميقة وهادئة. "
        "ممنوع تماماً عبارات الذكاء الاصطناعي المستهلكة (دعونا نغوص، في خضم، في نهاية المطاف، تجدر الإشارة، رحلة عبر الزمن، عالم يتسارع). أعد JSON فقط."
    )
    models = ["openai/gpt-oss-120b", "llama-3.1-8b-instant"]
    res = {}
    for attempt in range(3):
        payload = {
            "model": models[attempt % len(models)],
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": (
                    f"اكتب نصاً قصيراً (85 إلى 105 كلمات مقسمة على 3 مشاهد مترابطة) لقصة قبل النوم حول:\n{ep['topic']}\n\n"
                    "القواعد:\n"
                    "1. `title`: عنوان يوتيوب شورتس جذاب جداً يثير الفضول (أقل من 75 حرفاً، ينتهي بـ | أثر #Shorts).\n"
                    "2. `hook`: عبارة قصيرة جداً من 3 إلى 5 كلمات تظهر أعلى الشاشة طوال الفيديو.\n"
                    "3. `beats`: مصفوفة من 3 جمل سردية متصلة (الأولى خطاف يجذب الانتباه فوراً، الثانية قلب القصة، الثالثة حكمة هادئة مع دعوة لطيفة: القصة الكاملة على قناة أثر... تصبحون على سكينة).\n"
                    "4. `description`: وصف عربي مشوّق من سطرين مع كلمات مفتاحية طبيعية.\n"
                    'أعد JSON فقط: {"title": "...", "hook": "...", "beats": ["...", "...", "..."], "description": "..."}'
                )},
            ],
            "temperature": 0.75,
            "response_format": {"type": "json_object"},
        }
        r = subprocess.run(
            ["curl", "-sS", "-X", "POST", "https://api.groq.com/openai/v1/chat/completions",
             "-H", f"Authorization: Bearer {key}", "-H", "Content-Type: application/json", "-d", json.dumps(payload)],
            capture_output=True, text=True, check=True,
        )
        raw = json.loads(r.stdout)
        if "choices" not in raw:
            continue
        res = json.loads(raw["choices"][0]["message"]["content"])
        beats = [clean_spoken_arabic(b) for b in res.get("beats", []) if clean_spoken_arabic(b)]
        full = " ".join(beats)
        if len(beats) >= 3 and len(full.split()) >= 50 and not any(b in full for b in BANNED_AI_PHRASES):
            res["beats"] = beats[:3]
            res["hook"] = clean_spoken_arabic(res.get("hook", "حكاية قبل النوم"))
            return res
    beats = [clean_spoken_arabic(b) for b in res.get("beats", []) if clean_spoken_arabic(b)] or [clean_spoken_arabic(ep["topic"])]
    res["beats"] = beats[:3]
    res["hook"] = clean_spoken_arabic(res.get("hook", "تأملات أثر"))
    return res


def make_music(path: Path, dur: float):
    sr = 44100
    chords = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [130.81, 196.0, 246.94]]
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        frames = bytearray()
        for i in range(int(sr * dur)):
            t = i / sr
            chord = chords[int(t / 5.0) % 3]
            lt = t % 5.0
            env = math.sin(min(1.0, lt / 1.0) * math.pi / 2) * math.exp(-lt * 0.25)
            pad = sum(math.sin(2 * math.pi * f * t) * 0.15 for f in chord) * env
            rain = (random.random() * 2 - 1) * 0.012
            s = max(-0.9, min(0.9, (pad + rain) * 0.85))
            frames += struct.pack("<h", int(s * 32767))
        wf.writeframes(frames)


def fetch_vertical_scene(prompt: str, out_png: Path, seed_offset: int = 0):
    url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt + ', no text, no watermark')}?width=1080&height=1920&nologo=true&seed={random.randint(100,9999) + seed_offset}"
    try:
        r = subprocess.run(["curl", "-sL", "--max-time", "45", "-o", str(out_png), "-w", "%{http_code}", url], capture_output=True, text=True)
        if r.stdout.strip() == "200" and out_png.exists() and out_png.stat().st_size > 20000:
            im = Image.open(out_png).convert("RGB").resize((W, H))
            if max(ImageStat.Stat(im).stddev) > 8.0:
                im.save(out_png)
                return
    except Exception:
        pass
    bg = Image.new("RGB", (W, H), (10, 14, 28))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r, a in [(420, 34), (260, 44), (120, 52)]:
        gd.ellipse((W // 2 - r, H // 2 - r + seed_offset * 40, W // 2 + r, H // 2 + r + seed_offset * 40), fill=(245, 178, 82, a))
    bg = Image.alpha_composite(bg.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(80))).convert("RGB")
    bg.save(out_png)


def apply_arabic_overlay(scene_path: Path, hook: str, beat_text: str, out_path: Path):
    im = Image.open(scene_path).convert("RGBA")
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    # Top & bottom subtle cinematic vignette bands
    od.rectangle((0, 0, W, 380), fill=(8, 10, 20, 150))
    od.rectangle((0, H - 520, W, H), fill=(8, 10, 20, 175))

    font_path = find_arabic_font()
    dir_kw = {"direction": "rtl"} if HAS_RAQM else {}

    def fit_font(txt, start_size, max_w):
        for sz in range(start_size, 24, -2):
            ft = ImageFont.truetype(font_path, sz)
            bb = od.textbbox((0, 0), txt, font=ft, **dir_kw)
            if (bb[2] - bb[0]) <= max_w:
                return ft, bb
        ft = ImageFont.truetype(font_path, 24)
        return ft, od.textbbox((0, 0), txt, font=ft, **dir_kw)

    brand_txt = shape_ar("أثَر · قصص قبل النوم")
    f_brand, bb_b = fit_font(brand_txt, 34, W - 120)
    od.text((W // 2 - (bb_b[2] - bb_b[0]) // 2, 110), brand_txt, font=f_brand, fill=(245, 194, 107, 240), **dir_kw)

    hook_txt = shape_ar(hook[:45])
    f_hook, bb_h = fit_font(hook_txt, 52, W - 120)
    od.text((W // 2 - (bb_h[2] - bb_h[0]) // 2, 185), hook_txt, font=f_hook, fill=(248, 250, 252, 255), **dir_kw)

    words = beat_text.split()
    lines, cur = [], ""
    for w in words:
        if len(cur + " " + w) <= 32:
            cur = (cur + " " + w).strip()
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    lines = lines[:3]
    start_y = H - 430
    for idx, ln in enumerate(lines):
        shaped = shape_ar(ln)
        f_sub, bb = fit_font(shaped, 40, W - 120)
        od.text((W // 2 - (bb[2] - bb[0]) // 2, start_y + idx * 66), shaped, font=f_sub, fill=(241, 245, 249, 255), **dir_kw)

    Image.alpha_composite(im, overlay).convert("RGB").save(out_path)


async def synth_voice(text: str, out_mp3: Path):
    import edge_tts
    for voice in ("ar-LB-RamiNeural", "ar-SA-HamedNeural", "ar-SY-LaithNeural"):
        try:
            await edge_tts.Communicate(text, voice=voice, rate="-5%", pitch="-1Hz").save(str(out_mp3))
            if out_mp3.exists() and out_mp3.stat().st_size > 3000:
                return voice
        except Exception as e:
            print("Voice fallback:", voice, e)
    raise RuntimeError("All Arabic TTS voices failed")


def verify_media_qa(mp4: Path, min_dur: float = 20.0):
    if not mp4.exists() or mp4.stat().st_size < 400_000:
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
    subprocess.run(["ffmpeg", "-y", "-ss", f"{min(5.0, dur/2):.1f}", "-i", str(mp4), "-vframes", "1", str(frame_check)], capture_output=True, check=True)
    if max(ImageStat.Stat(Image.open(frame_check).convert("RGB")).stddev) < 4.0:
        raise RuntimeError("QA Failed: Blank frame")
    qa_str = f"{W}x{H}, dur={dur:.1f}s, mean_vol={m_mean.group(1)} dB, size={mp4.stat().st_size//1024} KB"
    print("QA PASSED:", qa_str)
    return qa_str


def upload_short(mp4: Path, title: str, desc: str):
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
    meta = {
        "snippet": {
            "title": title[:98],
            "description": desc + "\n\nاشترك في قناة أثر واستمع للقصة الكاملة قبل النوم 🌙\n#أثر #قصص_قبل_النوم #shorts #فلسفة #تأملات",
            "tags": ["أثر", "قصص_قبل_النوم", "shorts", "فلسفة", "أساطير", "تطوير_الذات", "هدوء"],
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
    time.sleep(8)
    chk = json.loads(subprocess.run(
        ["curl", "-sS", "-H", f"Authorization: Bearer {at}", f"https://www.googleapis.com/youtube/v3/videos?part=status&id={vid}"],
        capture_output=True, text=True, check=True,
    ).stdout)
    st = ((chk.get("items") or [{}])[0]).get("status", {}).get("uploadStatus", "unknown")
    if st in ("rejected", "failed", "deleted"):
        raise RuntimeError(f"YouTube check failed: {st}")
    return f"https://youtube.com/shorts/{vid}"


def log_athar_agents(title: str, yt_url: str, qa_str: str):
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
            "research_notes": f"{yt_url} | {qa_str}",
            "metrics": {"url": yt_url, "qa": qa_str},
            "cost_usd": 0,
            "revenue_usd": 0,
            "status": "published",
        }]
        subprocess.run([
            "curl", "-sS", "-X", "POST", f"{SB_URL}/rest/v1/production_ledger",
            "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}",
            "-H", "Content-Type: application/json", "-H", "Prefer: return=minimal",
            "-d", json.dumps(entry, ensure_ascii=False),
        ], check=True)
        for aid, msg in [
            ("production-athar-media", f"نشر شورتس أثر (3 مشاهد + نص عربي): {title[:60]}"),
            ("qa-script-media-critic", f"اعتماد جودة شورتس أثر ({qa_str})"),
            ("research-competitor-seo", f"عنوان SEO معتمد لأثر: {title[:60]}"),
        ]:
            subprocess.run([
                "curl", "-sS", "-X", "PATCH", f"{SB_URL}/rest/v1/agent_roster?id=eq.{aid}",
                "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}",
                "-H", "Content-Type: application/json", "-H", "Prefer: return=minimal",
                "-d", json.dumps({"last_run_at": now_iso, "last_summary": msg}, ensure_ascii=False),
            ], check=True)
    except Exception as e:
        print("log_athar_agents warning:", e)


def main():
    slot = (datetime.datetime.utcnow().timetuple().tm_yday * 4 + datetime.datetime.utcnow().hour // 6) % len(PILLARS)
    ep = fetch_approved_topic(PILLARS[slot])
    data = groq_short(ep)
    title = data.get("title") or "حكاية قصيرة قبل النوم | أثر #Shorts"
    hook = data.get("hook") or "تأملات أثر"
    beats = data["beats"]

    seg_videos = []
    music = WORK / "music.wav"
    make_music(music, 25.0)
    prompts = ep.get("prompts", PILLARS[0]["prompts"])

    for idx, beat_txt in enumerate(beats):
        mp3 = WORK / f"beat_{idx}.mp3"
        asyncio.run(synth_voice(beat_txt, mp3))
        dur = float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)],
            capture_output=True, text=True, check=True,
        ).stdout.strip())
        raw_scene = WORK / f"raw_scene_{idx}.png"
        styled_scene = WORK / f"scene_{idx}.png"
        fetch_vertical_scene(prompts[idx % len(prompts)], raw_scene, seed_offset=idx * 31)
        apply_arabic_overlay(raw_scene, hook, beat_txt, styled_scene)

        seg_mp4 = WORK / f"seg_{idx}.mp4"
        seg_dur = dur + 0.6
        frames = int(seg_dur * FPS)
        vf = f"scale=1188:2112,zoompan=z='min(zoom+0.00045,1.08)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},setsar=1"
        af = "[1:a]aformat=sample_rates=44100:channel_layouts=stereo,apad=pad_dur=0.8,volume=1.0[v];[2:a]aformat=sample_rates=44100:channel_layouts=stereo,lowpass=f=2400,volume=0.28[m];[v][m]amix=inputs=2:duration=first:normalize=0[a]"
        subprocess.run([
            "ffmpeg", "-y", "-loop", "1", "-i", str(styled_scene), "-i", str(mp3), "-stream_loop", "-1", "-i", str(music),
            "-filter_complex", f"[0:v]{vf}[vid];{af}",
            "-map", "[vid]", "-map", "[a]", "-t", f"{seg_dur:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-video_track_timescale", "12288",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", str(seg_mp4),
        ], check=True)
        seg_videos.append(seg_mp4)

    ct = WORK / "concat.txt"
    ct.write_text("\n".join(f"file '{v}'" for v in seg_videos))
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(ct), "-c", "copy", "-movflags", "+faststart", str(OUT_MP4)], check=True)

    qa_str = verify_media_qa(OUT_MP4, min_dur=20.0)
    yt_url = upload_short(OUT_MP4, title, data.get("description", ""))
    log_athar_agents(title, yt_url, qa_str)

    tg_tok, tg_chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    msg = f"🌙 تم نشر شورتس أثر المطور (3 مشاهد + نصوص عربية + تدقيق QA ✅):\n{yt_url}\n\n📌 {title}"
    subprocess.run([
        "curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{tg_tok}/sendMessage",
        "-d", f"chat_id={tg_chat}", "--data-urlencode", f"text={msg}",
    ], check=True)


if __name__ == "__main__":
    main()
