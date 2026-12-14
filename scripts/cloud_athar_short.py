#!/usr/bin/env python3
"""
Athar (أثر) Vertical YouTube Shorts (1080x1920, 35-45s)
- Clear, warm, human-sounding Arabic storytelling (no AI clichés, no garbled slang)
- Strict Pre-Publish QA Gate (ffprobe streams, audio volumedetect, frame stddev, YouTube status)
- Vertical 1080x1920 moving story scenes (Ken Burns) + harmonious night music (44.1kHz stereo)
"""
import asyncio, datetime, json, math, os, random, re, struct, subprocess, time, urllib.parse, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageStat

W, H, FPS = 1080, 1920, 24
WORK = Path("/tmp/athar_short")
WORK.mkdir(parents=True, exist_ok=True)
OUT_MP4 = WORK / "athar_short.mp4"

BANNED_AI_PHRASES = [
    "دعونا نغوص", "في خضم", "في نهاية المطاف", "تجدر الإشارة",
    "رحلة عبر الزمن", "تُنسج خيوط", "عالمٍ يتسارع", "عالم يتسارع",
    "لا يمكن إنكار", "بلا شك", "في هذا السياق", "يُعدّ هذا",
]

PILLARS = [
    {
        "title": "أجنحة من شمع: لماذا سقط إيكاروس؟ | أثر #Shorts",
        "topic": "لحظة طيران إيكاروس واقترابه من الشمس — تأمل إنساني هادئ عن الطموح والحدود",
        "prompt1": "vertical 9:16 oil painting of Icarus flying high above dark Aegean sea at night, warm golden moonlight, cinematic",
    },
    {
        "title": "السر الذي أخفاه كافكا قبل نومه | أثر #Shorts",
        "topic": "كيف حوّل كافكا خوفه ووحدته في ليالي براغ إلى كتابة صادقة تداوي الروح",
        "prompt1": "vertical 9:16 moody oil painting of foggy Prague cobblestone street with warm streetlamp at night, lone writer silhouette",
    },
    {
        "title": "لماذا ننسى ما نحب ونذكر ما يؤلمنا؟ | أثر #Shorts",
        "topic": "سؤال فلسفي هادئ قبل النوم عن الذاكرة والنسيان وكيف يحمينا العقل ليلاً",
        "prompt1": "vertical 9:16 peaceful starry night window with soft moonlight and glowing dust particles, serene oil painting",
    },
    {
        "title": "ما الذي ضاع ليلة حريق مكتبة الإسكندرية؟ | أثر #Shorts",
        "topic": "نظرة هادئة على ليلة ضياع أعظم مكتبة في التاريخ القديم وما بقي من أثر المعرفة",
        "prompt1": "vertical 9:16 ancient grand library of Alexandria with warm candlelight and glowing scrolls at night, atmospheric painting",
    },
]


def clean_spoken_arabic(text: str) -> str:
    text = re.sub(r"[*_#`\[\]()\"«»]", " ", text)
    text = re.sub(r"[A-Za-z]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def groq_short(ep):
    key = os.environ["GROQ_API_KEY"]
    system_msg = (
        "أنت راوي قصص إنساني دافئ لقناة «أثر». تكتب بأسلوب عربي فصيح معاصر وبسيط جداً، "
        "قريب من القلب والحديث الهادئ، بجمل قصيرة وموزونة، وبتشكيل خفيف على الكلمات التي قد تلتبس في النطق. "
        "ممنوع تماماً استخدام عبارات الذكاء الاصطناعي المستهلكة مثل: (دعونا نغوص، في خضم، في نهاية المطاف، "
        "تجدر الإشارة، رحلة عبر الزمن، عالم يتسارع). أعد JSON فقط."
    )
    models = ["llama-3.3-70b-versatile", "openai/gpt-oss-120b", "llama-3.1-8b-instant"]
    res = {}
    for attempt in range(3):
        payload = {
            "model": models[attempt % len(models)],
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": (
                    f"اكتب نصاً قصيراً (75 إلى 90 كلمة فقط) يُلقى بصوت هادئ قبل النوم حول: {ep['topic']}.\n"
                    "القواعد:\n"
                    "1. ابدأ بجملة تشدّ الانتباه فوراً بدون مقدمات.\n"
                    "2. استخدم لغة عربية واضحة وسلسة وبسيطة (فصحى ميسّرة بعيدة عن العامية المكسّرة وبعيدة عن التكلف).\n"
                    "3. ضع علامات الترقيم (، و ... و .) لتنظيم وقفات النفس.\n"
                    "4. اختم بجملة هادئة: القصة الكاملة تنتظركم على قناة أثر... تصبحون على سكينة.\n"
                    'أعد JSON فقط بهذا الشكل: {"script": "...", "description": "..."}'
                )},
            ],
            "temperature": 0.72,
            "response_format": {"type": "json_object"},
        }
        r = subprocess.run(
            ["curl", "-sS", "-X", "POST", "https://api.groq.com/openai/v1/chat/completions",
             "-H", f"Authorization: Bearer {key}", "-H", "Content-Type: application/json", "-d", json.dumps(payload)],
            capture_output=True, text=True, check=True,
        )
        raw = json.loads(r.stdout)
        if "choices" not in raw:
            print("Groq error:", raw)
            continue
        res = json.loads(raw["choices"][0]["message"]["content"])
        script = clean_spoken_arabic(res.get("script", ""))
        if len(script.split()) >= 55 and not any(b in script for b in BANNED_AI_PHRASES):
            res["script"] = script
            return res
        print(f"Script QA retry {attempt+1}: rejected AI cliché or length")
    res["script"] = clean_spoken_arabic(res.get("script", ""))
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


def fetch_vertical_scene(prompt: str, out_png: Path):
    url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt + ', no text, no watermark')}?width=1080&height=1920&nologo=true&seed={random.randint(100,9999)}"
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
    for r, a in [(420, 32), (260, 42), (120, 50)]:
        gd.ellipse((W // 2 - r, H // 2 - r, W // 2 + r, H // 2 + r), fill=(245, 178, 82, a))
    bg = Image.alpha_composite(bg.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(80))).convert("RGB")
    bg.save(out_png)


async def synth_voice(text: str, out_mp3: Path):
    import edge_tts
    for voice in ("ar-LB-RamiNeural", "ar-SA-HamedNeural", "ar-SY-LaithNeural"):
        try:
            await edge_tts.Communicate(text, voice=voice, rate="-6%", pitch="-1Hz").save(str(out_mp3))
            if out_mp3.exists() and out_mp3.stat().st_size > 5000:
                print("Synthesized voice with:", voice)
                return voice
        except Exception as e:
            print("Voice fallback error:", voice, e)
    raise RuntimeError("All Arabic TTS voices failed")


def verify_media_qa(mp4: Path, min_dur: float = 20.0):
    if not mp4.exists() or mp4.stat().st_size < 400_000:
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
        raise RuntimeError(f"QA Failed: Missing streams (v={len(v_streams)}, a={len(a_streams)})")
    if v_streams[0].get("width") != W or v_streams[0].get("height") != H:
        raise RuntimeError(f"QA Failed: Wrong resolution {v_streams[0].get('width')}x{v_streams[0].get('height')}")
    if dur < min_dur:
        raise RuntimeError(f"QA Failed: Duration too short ({dur:.1f}s < {min_dur}s)")

    vol = subprocess.run(["ffmpeg", "-i", str(mp4), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    m_mean = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", vol)
    if not m_mean or float(m_mean.group(1)) < -45.0:
        raise RuntimeError(f"QA Failed: Audio silent or too quiet ({m_mean.group(1) if m_mean else 'N/A'} dB)")

    frame_check = WORK / "qa_frame.png"
    subprocess.run(["ffmpeg", "-y", "-ss", f"{min(5.0, dur/2):.1f}", "-i", str(mp4), "-vframes", "1", str(frame_check)], capture_output=True, check=True)
    im = Image.open(frame_check).convert("RGB")
    if max(ImageStat.Stat(im).stddev) < 4.0:
        raise RuntimeError("QA Failed: Video frame is blank/black")
    print(f"QA PASSED: {W}x{H}, dur={dur:.1f}s, mean_vol={m_mean.group(1)} dB, size={mp4.stat().st_size//1024} KB")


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
            "description": desc + "\n\nاستمع للقصة الكاملة على قناة أثر 🌙\n#أثر #قصص_قبل_النوم #shorts",
            "tags": ["أثر", "قصص_قبل_النوم", "shorts", "فلسفة", "أساطير"],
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
        ["curl", "-sS", "-H", f"Authorization: Bearer {at}", f"https://www.googleapis.com/youtube/v3/videos?part=status,processingDetails&id={vid}"],
        capture_output=True, text=True, check=True,
    ).stdout)
    item = (chk.get("items") or [{}])[0]
    st = item.get("status", {}).get("uploadStatus", "unknown")
    if st in ("rejected", "failed", "deleted"):
        raise RuntimeError(f"YouTube post-upload check failed: {item}")
    print("YouTube upload verified:", vid, "uploadStatus=", st)
    return f"https://youtube.com/shorts/{vid}"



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
    ep = fetch_approved_topic(PILLARS[datetime.datetime.utcnow().timetuple().tm_yday % len(PILLARS)])
    data = groq_short(ep)
    mp3 = WORK / "voice.mp3"
    asyncio.run(synth_voice(data["script"], mp3))
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)], capture_output=True, text=True, check=True).stdout.strip())
    music = WORK / "music.wav"
    make_music(music, dur + 3.0)
    scene = WORK / "scene.png"
    fetch_vertical_scene(ep["prompt1"], scene)
    seg_dur = dur + 1.2
    frames = int(seg_dur * FPS)
    vf = f"scale=1188:2112,zoompan=z='min(zoom+0.0004,1.08)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},setsar=1,fade=t=in:st=0:d=0.8,fade=t=out:st={max(0.4, seg_dur-0.8):.2f}:d=0.8"
    af = "[1:a]aformat=sample_rates=44100:channel_layouts=stereo,apad=pad_dur=1.5,volume=1.0[v];[2:a]aformat=sample_rates=44100:channel_layouts=stereo,lowpass=f=2400,volume=0.30[m];[v][m]amix=inputs=2:duration=first:normalize=0[a]"
    subprocess.run([
        "ffmpeg", "-y", "-loop", "1", "-i", str(scene), "-i", str(mp3), "-stream_loop", "-1", "-i", str(music),
        "-filter_complex", f"[0:v]{vf}[vid];{af}",
        "-map", "[vid]", "-map", "[a]", "-t", f"{seg_dur:.2f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", "-movflags", "+faststart", str(OUT_MP4),
    ], check=True)
    verify_media_qa(OUT_MP4, min_dur=20.0)
    yt_url = upload_short(OUT_MP4, ep["title"], data.get("description", ""))
    tg_tok, tg_chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    subprocess.run([
        "curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{tg_tok}/sendMessage",
        "-d", f"chat_id={tg_chat}", "-d", f"text=📱 تم نشر شورتس جديد على قناة أثر (مدقق الجودة ✅):\n{yt_url}\n\n{ep['title']}",
    ], check=True)


if __name__ == "__main__":
    main()
