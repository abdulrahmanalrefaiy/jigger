#!/usr/bin/env python3
"""
Athar (أثر) Vertical YouTube Shorts (1080x1920, 35-45s)
- Discovery funnel for Athar long-form bedtime stories
- Levantine Shami voice (ar-SY-LaithNeural / ar-LB-RamiNeural at -3%)
- Vertical 1080x1920 moving story scenes (Ken Burns) + harmonious night music
"""
import asyncio, datetime, json, math, os, random, struct, subprocess, urllib.parse, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

W, H, FPS = 1080, 1920, 15
WORK = Path("/tmp/athar_short")
WORK.mkdir(parents=True, exist_ok=True)
OUT_MP4 = WORK / "athar_short.mp4"

PILLARS = [
    {"title": "أجنحة من شمع: لماذا سقط إيكاروس؟ | أثر #Shorts", "topic": "لحظة طيران إيكاروس واقترابه من الشمس — تأمل شامي سريع عن الطموح والحدود", "prompt1": "vertical 9:16 oil painting of Icarus flying high above dark Aegean sea at night, warm golden moonlight, cinematic"},
    {"title": "السر الذي أخفاه كافكا قبل نومه | أثر #Shorts", "topic": "كيف حول كافكا خوفه ووحدته في براغ إلى كتابة تداوي الروح", "prompt1": "vertical 9:16 moody oil painting of foggy Prague cobblestone street with warm streetlamp at night, lone writer silhouette"},
    {"title": "لماذا ننسى ما نحب ونذكر ما يؤلمنا؟ | أثر #Shorts", "topic": "سؤال فلسفي هادئ قبل النوم عن الذاكرة والنسيان", "prompt1": "vertical 9:16 peaceful starry night window with soft moonlight and glowing dust particles, serene oil painting"},
    {"title": "ما الذي ضاع ليلة حريق مكتبة الإسكندرية؟ | أثر #Shorts", "topic": "نظرة هادئة على ليلة ضياع أعظم مكتبة في التاريخ القديم", "prompt1": "vertical 9:16 ancient grand library of Alexandria with warm candlelight and glowing scrolls at night, atmospheric painting"},
]

def groq_short(ep):
    key = os.environ["GROQ_API_KEY"]
    payload = {
        "model": "openai/gpt-oss-120b",
        "messages": [
            {"role": "system", "content": "أنت راوي قناة أثر. تكتب مقطع شورتس قصير (35 ثانية) بلهجة شامية بيضاء راقية ودافئة تجذب المشاهد للقصة الكاملة. أعد JSON فقط."},
            {"role": "user", "content": f"""اكتب نص شورتس قصير (80-95 كلمة فقط) بلهجة شامية بيضاء دافئة ومؤثرة حول: {ep['topic']}.
اختم بدعوة هادئة: "القصة الكاملة موجودة على قناة أثر... تصبحون على سكينة."
أعد JSON: {{"script": "...", "description": "..."}}"""}
        ],
        "temperature": 0.78,
        "response_format": {"type": "json_object"},
    }
    r = subprocess.run(
        ["curl", "-sS", "-X", "POST", "https://api.groq.com/openai/v1/chat/completions",
         "-H", f"Authorization: Bearer {key}", "-H", "Content-Type: application/json", "-d", json.dumps(payload)],
        capture_output=True, text=True, check=True
    )
    return json.loads(json.loads(r.stdout)["choices"][0]["message"]["content"])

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
            rain = (random.random() * 2 - 1) * 0.015
            s = max(-0.9, min(0.9, (pad + rain) * 0.85))
            frames += struct.pack("<h", int(s * 32767))
        wf.writeframes(frames)

def fetch_vertical_scene(prompt: str, out_png: Path):
    url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt + ', no text, no watermark')}?width=1080&height=1920&nologo=true&seed={random.randint(100,9999)}"
    try:
        r = subprocess.run(["curl", "-sL", "--max-time", "45", "-o", str(out_png), "-w", "%{http_code}", url], capture_output=True, text=True)
        if r.stdout.strip() == "200" and out_png.exists() and out_png.stat().st_size > 20000:
            Image.open(out_png).convert("RGB").resize((W, H)).save(out_png)
            return
    except Exception:
        pass
    bg = Image.new("RGB", (W, H), (8, 11, 22))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r, a in [(380, 26), (220, 34)]:
        gd.ellipse((W // 2 - r, H // 2 - r, W // 2 + r, H // 2 + r), fill=(245, 178, 82, a))
    bg = Image.alpha_composite(bg.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(85))).convert("RGB")
    bg.save(out_png)

async def synth_voice(text: str, out_mp3: Path):
    import edge_tts
    for voice in ("ar-SY-LaithNeural", "ar-LB-RamiNeural"):
        try:
            await edge_tts.Communicate(text, voice=voice, rate="-3%", pitch="-1Hz").save(str(out_mp3))
            if out_mp3.exists() and out_mp3.stat().st_size > 2000:
                return
        except Exception:
            pass

def upload_short(mp4: Path, title: str, desc: str):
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
            "description": desc + "\n\nاستمع للقصة الكاملة على قناة أثر 🌙\n#أثر #قصص_قبل_النوم #shorts #لهجة_شامية",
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
        capture_output=True, text=True, check=True
    )
    up_url = next(ln.split(":", 1)[1].strip() for ln in init.stdout.splitlines() if ln.lower().startswith("location:"))
    up = json.loads(subprocess.run(
        ["curl", "-sS", "-X", "PUT", up_url, "-H", "Content-Type: video/mp4", "--data-binary", f"@{mp4}"],
        capture_output=True, text=True, check=True
    ).stdout)
    return f"https://youtube.com/shorts/{up['id']}"

def main():
    ep = PILLARS[datetime.datetime.utcnow().timetuple().tm_yday % len(PILLARS)]
    data = groq_short(ep)
    mp3 = WORK / "voice.mp3"
    asyncio.run(synth_voice(data["script"], mp3))
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)], capture_output=True, text=True, check=True).stdout.strip())
    music = WORK / "music.wav"
    make_music(music, dur + 2.0)
    scene = WORK / "scene.png"
    fetch_vertical_scene(ep["prompt1"], scene)
    seg_dur = dur + 1.0
    frames = int(seg_dur * FPS)
    vf = f"scale=1188:2112,zoompan=z='min(zoom+0.0005,1.08)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},fade=t=in:st=0:d=0.8,fade=t=out:st={max(0.4, seg_dur-0.8):.2f}:d=0.8"
    subprocess.run([
        "ffmpeg", "-y", "-loop", "1", "-i", str(scene), "-i", str(mp3), "-stream_loop", "-1", "-i", str(music),
        "-vf", vf, "-filter_complex", "[1:a]volume=1.0[v];[2:a]lowpass=f=2400,volume=0.34[m];[v][m]amix=inputs=2:duration=first:normalize=0[a]",
        "-map", "0:v", "-map", "[a]", "-t", f"{seg_dur:.2f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", str(OUT_MP4)
    ], check=True)
    yt_url = upload_short(OUT_MP4, ep["title"], data.get("description", ""))
    tg_tok, tg_chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    subprocess.run([
        "curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{tg_tok}/sendMessage",
        "-d", f"chat_id={tg_chat}", "-d", f"text=📱 تم نشر شورتس جديد على قناة أثر:\n{yt_url}\n\n{ep['title']}"
    ], check=True)

if __name__ == "__main__":
    main()
