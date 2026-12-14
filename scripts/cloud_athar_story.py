#!/usr/bin/env python3
"""
Athar (أثر) V3 — Cinematic Shami Bedtime Story Generator (1920x1080 Full HD)
- Warm, natural Levantine Shami storytelling (ar-SY-LaithNeural / ar-LB-RamiNeural at -3% pace)
- Story-matched 1920x1080 moving atmospheric scenes (Pollinations AI + Ken Burns zoompan + fades + PIL fallback)
- Audible, harmonious royalty-free night ambient music (normalize=0)
- 18-25+ minutes watch time with YouTube Chapters timestamps
"""
import asyncio, datetime, json, math, os, random, struct, subprocess, urllib.parse, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1920, 1080, 12
WORK = Path("/tmp/athar_cloud_story")
WORK.mkdir(parents=True, exist_ok=True)
OUT_MP4 = WORK / "athar_v3_shami.mp4"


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

def build_shami_story(ep):
    p1 = groq_chat([
        {"role": "system", "content": "أنت راوي قصص دافئ لقناة أثر. تكتب بلهجة شامية بيضاء راقية وسلسة ومفهومة للكبار والصغار، بعيدة عن التهجي والتكلف. أعد JSON فقط."},
        {"role": "user", "content": f"""اكتب النصف الأول من حلقة طويلة (حوالي 1000 كلمة) بلهجة شامية بيضاء دافئة ومريحة قبل النوم حول:
الموضوع: {ep['topic']}
العنوان: {ep['title']}

شروط السرد:
- لهجة شامية ناعمة وقريبة للقلب (مثل: "تخيّل معي بهالليل الهادئ..."، "بهاللحظة بالذات...") مع فواصل طبيعية للنفس.
- مناسبة للكبار والصغار، هادئة وتدعو للتأمل والسكينة.
- أضف لكل فصل `visual_prompt` بالإنجليزية يصف مشهداً سينمائياً ليلياً هادئاً يناسب أحداث الفصل بالضبط.

أعد JSON فقط:
{{
  "description": "وصف دافئ للحلقة باللهجة الشامية والعربية المبسطة",
  "chapters": [
    {{"heading": "المدخل: لحظة هدوء", "text": "...", "visual_prompt": "cinematic peaceful night sky over ancient sea, warm moonlight, oil painting style, soft atmospheric mist, no text"}},
    {{"heading": "الفصل الأول: البداية", "text": "...", "visual_prompt": "..."}},
    {{"heading": "الفصل الثاني: الحكاية بتكبر", "text": "...", "visual_prompt": "..."}},
    {{"heading": "الفصل الثالث: قلب القصة", "text": "...", "visual_prompt": "..."}}
  ]
}}"""}
    ])
    p2 = groq_chat([
        {"role": "system", "content": "أنت تكمل نفس القصة باللهجة الشامية البيضاء الدافئة والمريحة للنوم. أعد JSON فقط."},
        {"role": "user", "content": f"""أكمل النصف الثاني من نفس الحلقة حول: {ep['topic']} (حوالي 1000 كلمة إضافية) بنفس اللهجة الشامية الدافئة والهادئة، مع `visual_prompt` بالإنجليزية لكل فصل.
أعد JSON فقط:
{{
  "chapters": [
    {{"heading": "الفصل الرابع: المعنى المخفي", "text": "...", "visual_prompt": "..."}},
    {{"heading": "الفصل الخامس: شو منستفيد نحنا؟", "text": "...", "visual_prompt": "..."}},
    {{"heading": "الفصل السادس: السكون", "text": "...", "visual_prompt": "..."}},
    {{"heading": "خاتمة قبل النوم", "text": "كلمات مطمئنة وناعمة تودع المستمع لنوم عميق وتختم بعبارة: وهكذا يترك كل إنسان أثراً صامتاً في هذا الليل... تصبحون على سكينة.", "visual_prompt": "cozy quiet bedroom window at night with soft moonlight and distant stars, peaceful oil painting, no text"}}
  ]
}}"""}
    ])
    return ep["title"], p1.get("description", ""), p1.get("chapters", []) + p2.get("chapters", [])

def make_harmonious_music(path: Path, dur: float):
    sr = 44100
    # Warm felt-piano / ambient pad chord progression (Am9 -> Fmaj7 -> Cmaj9 -> G6)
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
            pad = 0.0
            for f in chord:
                pad += (math.sin(2 * math.pi * f * t) * 0.14 + math.sin(2 * math.pi * f * 2 * t) * 0.03)
            bass = math.sin(2 * math.pi * (chord[0] * 0.5) * t) * 0.11
            rain = (random.random() * 2 - 1) * 0.015
            s = max(-0.92, min(0.92, (pad * env + bass * env + rain) * 0.85))
            frames += struct.pack("<h", int(s * 32767))
        wf.writeframes(frames)

def fetch_scene_image(prompt: str, idx: int, out_png: Path):
    full_prompt = f"{prompt}, cinematic atmospheric lighting, deep night palette, ultra detailed, 16:9 widescreen, no text, no watermark"
    url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(full_prompt)}?width=1920&height=1080&nologo=true&seed={1000 + idx * 77}"
    for attempt in range(2):
        try:
            r = subprocess.run(
                ["curl", "-sL", "--max-time", "45", "-o", str(out_png), "-w", "%{http_code}", url],
                capture_output=True, text=True
            )
            if r.stdout.strip() == "200" and out_png.exists() and out_png.stat().st_size > 30000:
                # Verify valid image via PIL
                im = Image.open(out_png).convert("RGB").resize((W, H))
                im.save(out_png)
                return
        except Exception:
            pass
    # Clean atmospheric fallback if network image fails
    bg = Image.new("RGB", (W, H), (8, 11, 22))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    cx = W // 2 + (idx % 3 - 1) * 260
    cy = H // 2 - 80
    for r, a in [(440, 22), (280, 30), (140, 38)]:
        gd.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(245, 178, 82, a))
    glow = glow.filter(ImageFilter.GaussianBlur(85))
    bg = Image.alpha_composite(bg.convert("RGBA"), glow).convert("RGB")
    bg.save(out_png)

def fmt_ts(sec: float) -> str:
    m, s = divmod(int(sec), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

async def synth_shami_tts(text: str, out_mp3: Path):
    import edge_tts
    for voice in ("ar-SY-LaithNeural", "ar-LB-RamiNeural", "ar-SY-AmanyNeural"):
        try:
            comm = edge_tts.Communicate(text, voice=voice, rate="-3%", pitch="-1Hz")
            await comm.save(str(out_mp3))
            if out_mp3.exists() and out_mp3.stat().st_size > 2000:
                return voice
        except Exception as e:
            print("Voice fallback:", voice, e)
    raise RuntimeError("All Levantine TTS voices failed")

async def build_chapters_media(chapters, title):
    seg_videos, timestamps, cur_t = [], [], 0.0
    music = WORK / "harmonious_night.wav"
    make_harmonious_music(music, 48.0)

    for idx, ch in enumerate(chapters):
        mp3 = WORK / f"ch_{idx}.mp3"
        used_voice = await synth_shami_tts(ch["text"], mp3)
        dur = float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)],
            capture_output=True, text=True, check=True
        ).stdout.strip())
        timestamps.append(f"{fmt_ts(cur_t)} {ch['heading']}")

        scene_png = WORK / f"scene_{idx}.png"
        fetch_scene_image(ch.get("visual_prompt", "calm starry night over sea, oil painting"), idx, scene_png)

        seg_mp4 = WORK / f"seg_{idx}.mp4"
        seg_dur = dur + 1.5
        frames = int(seg_dur * FPS)
        # Smooth Ken Burns slow zoom & pan + soft fade in/out + audible harmonious music (normalize=0)
        vf = (
            f"scale=2112:1188,"
            f"zoompan=z='min(zoom+0.00035,1.08)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},"
            f"fade=t=in:st=0:d=1.2,fade=t=out:st={max(0.5, seg_dur - 1.2):.2f}:d=1.2"
        )
        subprocess.run([
            "ffmpeg", "-y", "-loop", "1", "-i", str(scene_png),
            "-i", str(mp3), "-stream_loop", "-1", "-i", str(music),
            "-vf", vf,
            "-filter_complex", "[1:a]volume=1.0[v];[2:a]lowpass=f=2400,volume=0.34[m];[v][m]amix=inputs=2:duration=first:normalize=0[a]",
            "-map", "0:v", "-map", "[a]", "-t", f"{seg_dur:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", str(seg_mp4)
        ], check=True)
        seg_videos.append(seg_mp4)
        cur_t += seg_dur
        print(f"Chapter {idx+1}/{len(chapters)} rendered ({used_voice}, {seg_dur:.1f}s)")

    # 3-minute peaceful sleep-sound outro with final scene
    outro_png = WORK / f"scene_{len(chapters)-1}.png"
    outro_mp4 = WORK / "seg_outro.mp4"
    timestamps.append(f"{fmt_ts(cur_t)} موسيقى هادئة للنوم العميق")
    subprocess.run([
        "ffmpeg", "-y", "-loop", "1", "-i", str(outro_png),
        "-stream_loop", "-1", "-i", str(music),
        "-vf", f"fade=t=in:st=0:d=1.5,fade=t=out:st=170:d=10",
        "-t", "180", "-af", "lowpass=f=2200,volume=0.38,afade=t=out:st=168:d=12",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
        "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "128k", str(outro_mp4)
    ], check=True)
    seg_videos.append(outro_mp4)

    ct = WORK / "concat_vid.txt"
    ct.write_text("\n".join(f"file '{v}'" for v in seg_videos))
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(ct), "-c", "copy", "-movflags", "+faststart", str(OUT_MP4)], check=True)
    return timestamps, cur_t + 180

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
    prev_ep = PILLAR_QUEUE[(datetime.datetime.utcnow().timetuple().tm_yday - 1) % len(PILLAR_QUEUE)]
    thread_note = f"\n\n🔗 خيط الحكاية المتصل: إذا أعجبتك هذه الرحلة، استمع أيضاً إلى الحلقة السابقة: {prev_ep['title']}"
    full_desc = desc + thread_note + "\n\n" + SIGNATURE_OUTRO + "\n\nفصول الحلقة:\n" + "\n".join(timestamps) + "\n\n#أثر #قصص_قبل_النوم #لهجة_شامية #فلسفة #أساطير #نوم_عميق"
    meta = {
        "snippet": {
            "title": title[:98],
            "description": full_desc[:4900],
            "tags": ["أثر", "قصص_قبل_النوم", "قصص_شامية", "فلسفة", "أساطير", "كافكا", "نوم_عميق"],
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
    title, desc, chapters = build_shami_story(ep)
    timestamps, total_sec = asyncio.run(build_chapters_media(chapters, title))
    yt_url = upload_athar(OUT_MP4, title, desc, timestamps)
    mins = int(total_sec // 60)
    tg_tok, tg_chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    subprocess.run([
        "curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{tg_tok}/sendMessage",
        "-d", f"chat_id={tg_chat}",
        "-d", f"text=🌙 تم نشر حلقة أثر الجديدة (لهجة شامية + مشاهد متحركة + موسيقى هادئة · {mins} دقيقة):\n{yt_url}\n\n📌 {title}"
    ], check=True)

if __name__ == "__main__":
    main()
