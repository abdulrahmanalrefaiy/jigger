#!/usr/bin/env python3
"""
Athar (أثر) — Long-Form 1920x1080 YouTube Bedtime Story Generator (Monetization / Watch-Time Edition)
- 16:9 Full HD (1920x1080) with subtle atmospheric night visuals & Arabic chapter cards
- 20-25+ minutes watch time via chained Groq story expansion (0 Gemini credits) + calming sleep outro
- High-CTR curiosity-driven Arabic titles + YouTube Chapters timestamps in description
- Royalty-free warm ambient pad + soft night rain
"""
import asyncio, datetime, json, math, os, random, struct, subprocess, urllib.parse, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1920, 1080
WORK = Path("/tmp/athar_cloud_story")
WORK.mkdir(parents=True, exist_ok=True)
OUT_MP4 = WORK / "athar_long_bedtime.mp4"

PILLAR_QUEUE = [
    {
        "pillar": "أساطير قديمة برؤية إنسانية",
        "title": "أجنحة من شمع: لماذا يسقط الحالمون حين يقتربون من الشمس؟ | قصة إيكاروس قبل النوم",
        "topic": "أسطورة إيكاروس وديدالوس في متاهة كريت، التحليق فوق البحر، والحدود الخفية بين الطموح والهلاك قبل النوم.",
    },
    {
        "pillar": "الأدب العالمي والسرد النفسي",
        "title": "الرجل الذي خاف من كل شيء... فكتب ما لم يجرؤ أحد على قوله | حكاية كافكا لنوم عميق",
        "topic": "الحكاية النفسية والإنسانية لفرانز كافكا في شوارع براغ الليلية، رسائله، وبحثه عن الأمان الداخلي عبر الكتابة.",
    },
    {
        "pillar": "فلسفة وتساؤلات وجودية",
        "title": "لماذا ننسى ما نحب ونذكر ما يؤلمنا؟ رحلة هادئة في فلسفة النسيان قبل النوم",
        "topic": "رحلة فلسفية وتأملية عميقة حول الذاكرة والنسيان، كيف يرتب العقل ذكرياتنا ليلاً، ومعنى أن نترك الماضي يرحل.",
    },
    {
        "pillar": "التاريخ والفكر",
        "title": "ليلة احترقت فيها ذاكرة العالم: ماذا ضاع للأبد في مكتبة الإسكندرية؟ | قصة قبل النوم",
        "topic": "رحلة تاريخية تأملية داخل أروقة مكتبة الإسكندرية القديمة، اللفائف المفقودة، وقيمة المعرفة في ذاكرة البشرية.",
    },
]

def groq_chat(messages):
    key = os.environ["GROQ_API_KEY"]
    payload = {
        "model": "openai/gpt-oss-120b",
        "messages": messages,
        "temperature": 0.78,
        "response_format": {"type": "json_object"},
    }
    r = subprocess.run(
        ["curl", "-sS", "-X", "POST", "https://api.groq.com/openai/v1/chat/completions",
         "-H", f"Authorization: Bearer {key}", "-H", "Content-Type: application/json", "-d", json.dumps(payload)],
        capture_output=True, text=True, check=True
    )
    return json.loads(json.loads(r.stdout)["choices"][0]["message"]["content"])

def build_long_story(ep):
    # Part 1: Intro + Chapters 1-4 (~1,200 words)
    p1 = groq_chat([
        {"role": "system", "content": "أنت الكاتب والراوي الرئيسي لقناة أثر (قصص طويلة قبل النوم). أسلوبك أدبي دافئ وبطيء ومريح للنوم. أعد JSON فقط."},
        {"role": "user", "content": f"""اكتب النصف الأول من حلقة طويلة (حوالي 1200 كلمة) لقناة أثر حول:
الموضوع: {ep['topic']}
العنوان: {ep['title']}
أعد JSON يحتوي على:
{{
  "description": "وصف تأملي جذاب يشجع على الاستماع الكامل والاشتراك",
  "chapters": [
    {{"heading": "المدخل: تهيئة السكون", "text": "مقدمة حسية دافئة تبطئ التنفس وتهيئ للنوم (250 كلمة)"}},
    {{"heading": "الفصل الأول: البداية", "text": "سرد عميق وغني بالتفاصيل (320 كلمة)"}},
    {{"heading": "الفصل الثاني: التحول", "text": "تعمق نفسي وفلسفي هادئ (320 كلمة)"}},
    {{"heading": "الفصل الثالث: قلب الحكاية", "text": "سرد تأملي متزن (320 كلمة)"}}
  ]
}}"""}
    ])
    # Part 2: Chapters 4-7 + Sleep Outro (~1,200 words)
    p2 = groq_chat([
        {"role": "system", "content": "أنت تكمل الحلقة نفسها بنفس الأسلوب الدافئ البطيء المريح للنوم. أعد JSON فقط."},
        {"role": "user", "content": f"""أكمل النصف الثاني من نفس الحلقة حول: {ep['topic']} (حوالي 1200 كلمة إضافية) دون تكرار.
أعد JSON يحتوي على:
{{
  "chapters": [
    {{"heading": "الفصل الرابع: ما وراء المشهد", "text": "تأمل إنساني عميق (320 كلمة)"}},
    {{"heading": "الفصل الخامس: الحكمة الصامتة", "text": "ربط الحكاية بحياتنا الليلية ومخاوفنا (320 كلمة)"}},
    {{"heading": "الفصل السادس: السكينة", "text": "تهدئة تدريجية للإيقاع (300 كلمة)"}},
    {{"heading": "خاتمة قبل النوم", "text": "كلمات مطمئنة أخيرة تنسحب بهدوء نحو النوم (250 كلمة)"}}
  ]
}}"""}
    ])
    chapters = p1.get("chapters", []) + p2.get("chapters", [])
    return ep["title"], p1.get("description", ""), chapters

def make_night_ambient(path: Path, dur: float):
    sr = 44100
    chords = [[196.0, 246.94, 293.66], [174.61, 220.0, 261.63], [146.83, 220.0, 261.63], [164.81, 196.0, 246.94]]
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        frames = bytearray()
        for i in range(int(sr * dur)):
            t = i / sr
            chord = chords[int(t / 8.0) % 4]
            lt = t % 8.0
            env = math.sin(min(1.0, lt / 2.0) * math.pi / 2) * math.exp(-lt * 0.2)
            pad = sum(math.sin(2 * math.pi * f * t) * 0.13 for f in chord) * env
            rain = (random.random() * 2 - 1) * 0.02
            s = max(-0.9, min(0.9, pad + rain))
            frames += struct.pack("<h", int(s * 32767))
        wf.writeframes(frames)

def shape_ar(txt: str) -> str:
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(txt))
    except Exception:
        return txt

def render_chapter_card(heading: str, title: str, out_png: Path):
    bg = Image.new("RGB", (W, H), (7, 9, 17))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r, a in [(460, 22), (300, 28), (150, 36)]:
        gd.ellipse((W // 2 - r, H // 2 - r, W // 2 + r, H // 2 + r), fill=(245, 178, 82, a))
    glow = glow.filter(ImageFilter.GaussianBlur(95))
    bg = Image.alpha_composite(bg.convert("RGBA"), glow).convert("RGB")
    d = ImageDraw.Draw(bg)
    # Subtle stars
    rng = random.Random(42)
    for _ in range(90):
        sx, sy = rng.randint(40, W - 40), rng.randint(40, H - 40)
        sr = rng.randint(1, 2)
        d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(210, 215, 230))
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    f_big = ImageFont.truetype(font_path, 48)
    f_sm = ImageFont.truetype(font_path, 30)
    h_ar = shape_ar(heading)
    t_ar = shape_ar(title.split("|")[0].strip()[:62])
    b_ch = shape_ar("أثر · قصص قبل النوم")
    for text, y, fnt, col in [
        (b_ch, 340, f_sm, (245, 178, 82)),
        (t_ar, 440, f_big, (244, 244, 246)),
        (h_ar, 560, f_sm, (175, 182, 198)),
    ]:
        bb = d.textbbox((0, 0), text, font=fnt)
        d.text((W // 2 - (bb[2] - bb[0]) // 2, y), text, font=fnt, fill=col)
    bg.save(out_png)

def fmt_ts(sec: float) -> str:
    m, s = divmod(int(sec), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

async def build_chapters_media(chapters, title):
    import edge_tts
    seg_videos, timestamps, cur_t = [], [], 0.0
    music = WORK / "night_loop.wav"
    make_night_ambient(music, 64.0)

    for idx, ch in enumerate(chapters):
        mp3 = WORK / f"ch_{idx}.mp3"
        comm = edge_tts.Communicate(ch["text"], voice="ar-EG-ShakirNeural", rate="-12%", pitch="-3Hz")
        await comm.save(str(mp3))
        dur = float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)],
            capture_output=True, text=True, check=True
        ).stdout.strip())
        timestamps.append(f"{fmt_ts(cur_t)} {ch['heading']}")
        card = WORK / f"card_{idx}.png"
        render_chapter_card(ch["heading"], title, card)
        seg_mp4 = WORK / f"seg_{idx}.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-loop", "1", "-i", str(card),
            "-i", str(mp3), "-stream_loop", "-1", "-i", str(music),
            "-filter_complex", "[1:a]volume=1.0[v];[2:a]lowpass=f=1450,volume=0.22[m];[v][m]amix=inputs=2:duration=first[a]",
            "-map", "0:v", "-map", "[a]", "-t", str(dur + 1.0),
            "-c:v", "libx264", "-tune", "stillimage", "-preset", "veryfast", "-crf", "24",
            "-pix_fmt", "yuv420p", "-r", "6", "-c:a", "aac", "-b:a", "128k", str(seg_mp4)
        ], check=True)
        seg_videos.append(seg_mp4)
        cur_t += dur + 1.0

    # Add 4-minute peaceful ambient sleep-sound outro so listeners fall asleep smoothly
    outro_card = WORK / "card_outro.png"
    render_chapter_card("أصوات ليلية هادئة للنوم العميق", title, outro_card)
    outro_mp4 = WORK / "seg_outro.mp4"
    timestamps.append(f"{fmt_ts(cur_t)} أصوات ليلية هادئة للنوم")
    subprocess.run([
        "ffmpeg", "-y", "-loop", "1", "-i", str(outro_card),
        "-stream_loop", "-1", "-i", str(music),
        "-t", "240", "-af", "lowpass=f=1300,volume=0.28,afade=t=out:st=230:d=10",
        "-c:v", "libx264", "-tune", "stillimage", "-preset", "veryfast", "-crf", "25",
        "-pix_fmt", "yuv420p", "-r", "6", "-c:a", "aac", "-b:a", "128k", str(outro_mp4)
    ], check=True)
    seg_videos.append(outro_mp4)

    ct = WORK / "concat_vid.txt"
    ct.write_text("\n".join(f"file '{v}'" for v in seg_videos))
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(ct), "-c", "copy", "-movflags", "+faststart", str(OUT_MP4)], check=True)
    return timestamps, cur_t + 240

def upload_athar(mp4: Path, title: str, desc: str, timestamps):
    data = urllib.parse.urlencode({
        "client_id": os.environ["YOUTUBE_CLIENT_ID"],
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": os.environ["YOUTUBE_ATHAR_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    })
    at = json.loads(subprocess.run(
        ["curl", "-sS", "-X", "POST", "https://oauth2.googleapis.com/token", "-H", "Content-Type: application/x-www-form-urlencoded", "-d", data],
        capture_output=True, text=True, check=True
    ).stdout)["access_token"]
    full_desc = desc + "\n\nفصول الحلقة:\n" + "\n".join(timestamps) + "\n\n#أثر #قصص_قبل_النوم #فلسفة #أساطير #أدب_عالمي #نوم_عميق"
    meta = {
        "snippet": {
            "title": title[:98],
            "description": full_desc[:4900],
            "tags": ["أثر", "قصص_قبل_النوم", "فلسفة", "أساطير", "كافكا", "دوستويفسكي", "نوم_عميق"],
            "categoryId": "24",
            "defaultLanguage": "ar",
        },
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
    }
    init = subprocess.run(
        ["curl", "-sS", "-i", "-X", "POST", "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
         "-H", f"Authorization: Bearer {at}", "-H", "Content-Type: application/json; charset=UTF-8",
         "-H", f"X-Upload-Content-Length: {mp4.stat().st_size}", "-H", "X-Upload-Content-Type: video/mp4", "-d", json.dumps(meta)],
        capture_output=True, text=True, check=True
    )
    up_url = next(ln.split(":", 1)[1].strip() for ln in init.stdout.splitlines() if ln.lower().startswith("location:"))
    up = json.loads(subprocess.run(
        ["curl", "-sS", "-X", "PUT", up_url, "-H", "Content-Type: video/mp4", "--data-binary", f"@{mp4}"],
        capture_output=True, text=True, check=True
    ).stdout)
    return f"https://youtu.be/{up['id']}"

def main():
    day_idx = datetime.datetime.utcnow().timetuple().tm_yday
    ep = PILLAR_QUEUE[day_idx % len(PILLAR_QUEUE)]
    title, desc, chapters = build_long_story(ep)
    timestamps, total_sec = asyncio.run(build_chapters_media(chapters, title))
    yt_url = upload_athar(OUT_MP4, title, desc, timestamps)
    mins = int(total_sec // 60)
    tg_tok, tg_chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    subprocess.run([
        "curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{tg_tok}/sendMessage",
        "-d", f"chat_id={tg_chat}",
        "-d", f"text=🌙 تم نشر حلقة طويلة جديدة على قناة أثر (1920×1080 · {mins} دقيقة):\n{yt_url}\n\n📌 {title}"
    ], check=True)

if __name__ == "__main__":
    main()
