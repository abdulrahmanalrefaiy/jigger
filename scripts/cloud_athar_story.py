#!/usr/bin/env python3
import asyncio, datetime, json, math, os, random, struct, subprocess, urllib.parse, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

W, H = 1280, 720
WORK = Path("/tmp/athar_cloud_story")
WORK.mkdir(parents=True, exist_ok=True)
OUT_MP4 = WORK / "athar_bedtime_story.mp4"

PILLAR_QUEUE = [
    {
        "pillar": "أساطير قديمة برؤية إنسانية",
        "title": "أجنحة من شمع: قصة إيكاروس والحدود الخفية بين الطموح والهلاك | أثر قصص قبل النوم",
        "topic": "أسطورة إيكاروس وديدالوس برؤية إنسانية تأملية هادئة عن الطموح البشري، التحليق، والحدود الخفية بين الحلم والهلاك قبل النوم.",
    },
    {
        "pillar": "الأدب العالمي والسرد النفسي",
        "title": "الرجل الذي خاف من عالمه: حكاية كافكا والبحث عن الأمان في الكتابة | أثر قصص قبل النوم",
        "topic": "الحكاية النفسية والإنسانية لفرانز كافكا، كيف تحولت مخاوفه ووحدته في براغ إلى ملاذ أدبي هادئ وعميق.",
    },
    {
        "pillar": "فلسفة وتساؤلات وجودية",
        "title": "هل نختار ذكرياتنا أم تختارنا؟ رحلة هادئة في فلسفة النسيان | أثر قصص قبل النوم",
        "topic": "تأمل فلسفي هادئ قبل النوم حول طبيعة الذاكرة والنسيان، ولماذا يحتفظ العقل ببعض اللحظات ويترك أخرى ترحل.",
    },
    {
        "pillar": "التاريخ والفكر",
        "title": "حريق مكتبة الإسكندرية: قصة ما ضاع من ذاكرة البشرية في ليلة واحدة | أثر قصص قبل النوم",
        "topic": "رحلة تاريخية تأملية هادئة داخل أروقة مكتبة الإسكندرية القديمة، وماذا تعني خسارة المعرفة لذاكرة الإنسان.",
    },
    {
        "pillar": "أساطير قديمة برؤية إنسانية",
        "title": "سيزيف والصخرة: تأمل هادئ في معنى الاستمرار رغم العبث | أثر قصص قبل النوم",
        "topic": "قراءة إنسانية هادئة لأسطورة سيزيف بين العقاب الأبدي والرضا الداخلي والسلام مع الطريق.",
    },
    {
        "pillar": "الأدب العالمي والسرد النفسي",
        "title": "ليالي تولستوي الأخيرة: عندما يبحث الكاتب عن البساطة بعد المجد | أثر قصص قبل النوم",
        "topic": "قصة ليو تولستوي في سنواته الأخيرة وبحثه الروحي عن الهدوء والمعنى بعيداً عن ضجيج الشهرة.",
    },
]

def pick_episode():
    day_idx = datetime.datetime.utcnow().timetuple().tm_yday
    return PILLAR_QUEUE[day_idx % len(PILLAR_QUEUE)]

def groq_bedtime(ep):
    key = os.environ["GROQ_API_KEY"]
    prompt = f"""أنت الكاتب والراوي الرئيسي لقناة "أثر" (قصص قبل النوم).
أسلوب القناة: مزيج عميق من الأساطير القديمة، الأدب العالمي (كافكا، دوستويفسكي، تولستوي)، الفلسفة الوجودية، والتاريخ الفكري — بأسلوب عربي فصيح، دافئ، شاعري، هادئ الإيقاع ومناسب للنوم العميق (بدون وعظ مباشر أو أسلوب آلي رتيب).

اكتب حلقة كاملة حول:
الموضوع: {ep["topic"]}
المحور: {ep["pillar"]}
العنوان المقترح: {ep["title"]}

اكتب 5 فصول مترابطة وطويلة نسبياً (900 إلى 1200 كلمة إجمالاً) تبدأ بمدخل حسي هادئ يهيّئ المستمع للنوم، ثم سرد عميق وتأملي، وتنتهي بخاتمة مطمئنة تترك أثراً هادئاً.

أعد JSON فقط بهذا الشكل:
{{
  "title": "{ep["title"]}",
  "description": "وصف تأملي هادئ للحلقة مع دعوة للاشتراك في قناة أثر",
  "chapters": [
    {{"heading": "المدخل", "text": "..."}},
    {{"heading": "الفصل الأول", "text": "..."}},
    {{"heading": "الفصل الثاني", "text": "..."}},
    {{"heading": "الفصل الثالث", "text": "..."}},
    {{"heading": "خاتمة قبل النوم", "text": "..."}}
  ]
}}"""
    payload = {
        "model": "openai/gpt-oss-120b",
        "messages": [
            {"role": "system", "content": "Return strict valid JSON only. Write literary, contemplative, warm Arabic prose designed for late-night sleep listening."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.75,
        "response_format": {"type": "json_object"},
    }
    r = subprocess.run(
        ["curl", "-sS", "-X", "POST", "https://api.groq.com/openai/v1/chat/completions",
         "-H", f"Authorization: Bearer {key}", "-H", "Content-Type: application/json", "-d", json.dumps(payload)],
        capture_output=True, text=True, check=True
    )
    return json.loads(json.loads(r.stdout)["choices"][0]["message"]["content"])

def make_night_ambient(path: Path, dur: float):
    sr = 44100
    chords = [[196.0, 246.94, 293.66], [174.61, 220.0, 261.63], [146.83, 220.0, 261.63], [164.81, 196.0, 246.94]]
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        frames = bytearray()
        for i in range(int(sr * dur)):
            t = i / sr
            chord = chords[int(t / 6.0) % 4]
            lt = t % 6.0
            env = math.sin(min(1.0, lt / 1.5) * math.pi / 2) * math.exp(-lt * 0.25)
            pad = sum(math.sin(2 * math.pi * f * t) * 0.14 for f in chord) * env
            rain = (random.random() * 2 - 1) * 0.022
            s = max(-0.9, min(0.9, pad + rain))
            frames += struct.pack("<h", int(s * 32767))
        wf.writeframes(frames)

async def build_arabic_tts(chapters):
    import edge_tts
    files, cur_t = [], 0.0
    for idx, ch in enumerate(chapters):
        mp3 = WORK / f"ch_{idx}.mp3"
        comm = edge_tts.Communicate(ch["text"], voice="ar-EG-ShakirNeural", rate="-12%", pitch="-3Hz")
        await comm.save(str(mp3))
        dur = float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)],
            capture_output=True, text=True, check=True
        ).stdout.strip())
        cur_t += dur
        files.append(mp3)
    ct = WORK / "concat.txt"
    ct.write_text("\n".join(f"file '{f}'" for f in files))
    voice = WORK / "voice.mp3"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(ct), "-c", "copy", str(voice)], check=True)
    return voice, cur_t

def upload_athar(mp4: Path, title: str, desc: str):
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
    meta = {
        "snippet": {
            "title": title[:98],
            "description": desc + "\n\n#أثر #قصص_قبل_النوم #فلسفة #أساطير #أدب_عالمي #نوم_عميق",
            "tags": ["أثر", "قصص_قبل_النوم", "فلسفة", "أساطير", "كافكا", "دوستويفسكي", "تاريخ"],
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
    ep = pick_episode()
    story = groq_bedtime(ep)
    voice, dur = asyncio.run(build_arabic_tts(story["chapters"]))
    music = WORK / "night.wav"
    make_night_ambient(music, min(dur + 2.0, 96.0))

    bg = Image.new("RGB", (W, H), (8, 10, 18))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r, a in [(300, 24), (190, 32), (95, 40)]:
        gd.ellipse((W // 2 - r, H // 2 - r, W // 2 + r, H // 2 + r), fill=(245, 178, 82, a))
    glow = glow.filter(ImageFilter.GaussianBlur(75))
    bg = Image.alpha_composite(bg.convert("RGBA"), glow).convert("RGB")
    bg_path = WORK / "night_bg.png"
    bg.save(bg_path)

    subprocess.run([
        "ffmpeg", "-y", "-loop", "1", "-i", str(bg_path),
        "-i", str(voice), "-stream_loop", "-1", "-i", str(music),
        "-filter_complex", "[1:a]volume=1.0[v];[2:a]lowpass=f=1500,volume=0.22[m];[v][m]amix=inputs=2:duration=first[a]",
        "-map", "0:v", "-map", "[a]", "-t", str(dur + 1.5),
        "-c:v", "libx264", "-tune", "stillimage", "-crf", "23", "-pix_fmt", "yuv420p", "-r", "10", "-c:a", "aac", "-movflags", "+faststart", str(OUT_MP4)
    ], check=True)

    yt_url = upload_athar(OUT_MP4, story.get("title", ep["title"]), story.get("description", ""))
    tg_tok, tg_chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    subprocess.run([
        "curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{tg_tok}/sendMessage",
        "-d", f"chat_id={tg_chat}",
        "-d", f"text=🌙 تم نشر حلقة جديدة على قناة أثر ({ep['pillar']}):\n{yt_url}\n\n📌 {story.get('title', ep['title'])}"
    ], check=True)

if __name__ == "__main__":
    main()
