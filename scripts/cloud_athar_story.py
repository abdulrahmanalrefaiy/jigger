#!/usr/bin/env python3
import asyncio, json, math, os, random, struct, subprocess, urllib.parse, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

W, H = 1280, 720
WORK = Path("/tmp/athar_cloud_story")
WORK.mkdir(parents=True, exist_ok=True)
OUT_MP4 = WORK / "athar_bedtime_story.mp4"

THEMES = [
    "حكاية مسافر في قطار ليلي هادئ يمر بقرى الجبال القديمة",
    "قصة أمين مكتبة قديمة يكتشف رسائل منسية بين صفحات الكتب",
    "حكاية صانع ساعات في حي هادئ يتعلم معنى السكينة",
    "ليلة مطر في مقهى دافئ على ضفاف النهر وحكاية عابر سبيل",
]

def groq_bedtime():
    key = os.environ["GROQ_API_KEY"]
    theme = random.choice(THEMES)
    payload = {
        "model": "openai/gpt-oss-120b",
        "messages": [
            {"role": "system", "content": "You are a gentle Arabic storyteller for 'أثر' (قصص قبل النوم). Return strict JSON only."},
            {"role": "user", "content": f"""اكتب قصة قبل النوم عربية فصحى دافئة وهادئة ومريحة للنوم (حوالي 500-700 كلمة مقسمة على 4 فصول) حول: "{theme}".
أعد JSON فقط:
{{
  "title": "عنوان هادئ وجذاب لقصة قبل النوم | أثر",
  "description": "وصف مريح للحلقة",
  "chapters": [
    {{"heading": "الفصل الأول", "text": "..."}},
    {{"heading": "الفصل الثاني", "text": "..."}},
    {{"heading": "الفصل الثالث", "text": "..."}},
    {{"heading": "الخاتمة", "text": "..."}}
  ]
}}"""}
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
    chords = [[196.0, 246.94, 293.66], [174.61, 220.0, 261.63], [146.83, 220.0, 261.63]]
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        frames = bytearray()
        for i in range(int(sr * dur)):
            t = i / sr
            chord = chords[int(t / 6.0) % 3]
            lt = t % 6.0
            env = math.sin(min(1.0, lt / 1.5) * math.pi / 2) * math.exp(-lt * 0.25)
            pad = sum(math.sin(2 * math.pi * f * t) * 0.14 for f in chord) * env
            rain = (random.random() * 2 - 1) * 0.025
            s = max(-0.9, min(0.9, pad + rain))
            frames += struct.pack("<h", int(s * 32767))
        wf.writeframes(frames)

async def build_arabic_tts(chapters):
    import edge_tts
    files, cur_t = [], 0.0
    for idx, ch in enumerate(chapters):
        mp3 = WORK / f"ch_{idx}.mp3"
        comm = edge_tts.Communicate(ch["text"], voice="ar-EG-ShakirNeural", rate="-10%", pitch="-2Hz")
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
            "description": desc + "\n\n#قصص_قبل_النوم #أثر #قصص_عربية #استرخاء",
            "tags": ["قصص_قبل_النوم", "أثر", "قصص_عربية", "هدوء", "نوم"],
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
    story = groq_bedtime()
    voice, dur = asyncio.run(build_arabic_tts(story["chapters"]))
    music = WORK / "night.wav"
    make_night_ambient(music, min(dur + 2.0, 90.0))

    bg = Image.new("RGB", (W, H), (8, 10, 18))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r, a in [(280, 26), (170, 34), (90, 42)]:
        gd.ellipse((W // 2 - r, H // 2 - r, W // 2 + r, H // 2 + r), fill=(245, 178, 82, a))
    glow = glow.filter(ImageFilter.GaussianBlur(70))
    bg = Image.alpha_composite(bg.convert("RGBA"), glow).convert("RGB")
    bg_path = WORK / "night_bg.png"
    bg.save(bg_path)

    subprocess.run([
        "ffmpeg", "-y", "-loop", "1", "-i", str(bg_path),
        "-i", str(voice), "-stream_loop", "-1", "-i", str(music),
        "-filter_complex", "[1:a]volume=1.0[v];[2:a]lowpass=f=1600,volume=0.25[m];[v][m]amix=inputs=2:duration=first[a]",
        "-map", "0:v", "-map", "[a]", "-t", str(dur + 1.0),
        "-c:v", "libx264", "-tune", "stillimage", "-crf", "23", "-pix_fmt", "yuv420p", "-r", "10", "-c:a", "aac", "-movflags", "+faststart", str(OUT_MP4)
    ], check=True)

    yt_url = upload_athar(OUT_MP4, story["title"], story.get("description", ""))
    tg_tok, tg_chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    subprocess.run([
        "curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{tg_tok}/sendMessage",
        "-d", f"chat_id={tg_chat}",
        "-d", f"text=🌙 تم نشر قصة قبل النوم اليومية على قناة أثر:\n{yt_url}\n\n📌 {story['title']}"
    ], check=True)

if __name__ == "__main__":
    main()
