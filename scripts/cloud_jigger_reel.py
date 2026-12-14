#!/usr/bin/env python3
import asyncio, datetime, json, math, os, random, struct, subprocess, urllib.parse, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
WORK = Path("/tmp/jigger_cloud_reel")
WORK.mkdir(parents=True, exist_ok=True)
OUT_MP4 = WORK / "jigger_short.mp4"
SB_URL = "https://gwhwevsjfrqewvoeaquz.supabase.co"

TOPICS = [
    "3 numbers every bar manager checks before locking up at 2 AM (speed-rail variance, top-5 par levels, 30-sec bottle log)",
    "Why a 15ml free-pour drift costs $142 a weekend across 80 cocktails — real bar math",
    "How to stop iced coffee and cocktail recipes from tasting different on every shift",
    "Why Sunday night Excel inventory sheets are always wrong — and the 2-minute shift fix",
]


def fetch_approved_topic():
    svc = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not svc:
        return None
    try:
        url = f"{SB_URL}/rest/v1/production_ledger?department=eq.%D8%A7%D9%84%D8%A3%D8%A8%D8%AD%D8%A7%D8%AB&project=eq.jigger&status=eq.approved&order=created_at.desc&limit=1"
        r = subprocess.run(
            ["curl", "-sS", url, "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}"],
            capture_output=True, text=True, check=True,
        )
        rows = json.loads(r.stdout)
        if isinstance(rows, list) and rows:
            notes = (rows[0].get("research_notes") or "").strip()
            if notes:
                print(f"Using approved research topic from ledger: {notes[:80]}")
                return notes
    except Exception as e:
        print("fetch_approved_topic fallback:", e)
    return None


def log_production(title: str, yt_url: str, qa_summary: str):
    svc = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not svc:
        return
    now_iso = datetime.datetime.utcnow().isoformat() + "Z"
    try:
        entry = [{
            "department": "الإنتاج",
            "agent_id": "media-jigger-reels",
            "project": "jigger",
            "task_title": f"نشر شورتس جيكر: {title[:75]}",
            "research_notes": f"{yt_url} | {qa_summary}",
            "metrics": {"url": yt_url, "qa": qa_summary},
            "cost_usd": 0,
            "revenue_usd": 0,
            "status": "published",
        }]
        subprocess.run(
            ["curl", "-sS", "-X", "POST", f"{SB_URL}/rest/v1/production_ledger",
             "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}",
             "-H", "Content-Type: application/json", "-H", "Prefer: return=minimal",
             "-d", json.dumps(entry, ensure_ascii=False)],
            check=True,
        )
        subprocess.run(
            ["curl", "-sS", "-X", "PATCH", f"{SB_URL}/rest/v1/agent_roster?id=eq.media-jigger-reels",
             "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}",
             "-H", "Content-Type: application/json", "-H", "Prefer: return=minimal",
             "-d", json.dumps({"last_run_at": now_iso, "last_summary": f"نشر شورتس جيكر ({qa_summary})"}, ensure_ascii=False)],
            check=True,
        )
    except Exception as e:
        print("log_production warning:", e)


def groq_story():
    key = os.environ["GROQ_API_KEY"]
    topic = fetch_approved_topic() or random.choice(TOPICS)
    payload_base = {
        "messages": [
            {"role": "system", "content": "Return strict JSON only. Sound like a real veteran bar manager talking naturally to peers."},
            {"role": "user", "content": f"""Write a 35-second YouTube Short script on: "{topic}".
Rules:
- Value first: give real bar/cafe numbers and practical insight.
- Natural spoken English with contractions ("you're", "don't", "here's"). Zero AI hype words.
- Mention barmx.pages.dev naturally only in the final CTA beat.
Return JSON:
{{
  "title": "Short punchy YouTube title under 80 chars + #Shorts",
  "headline": "BIG 4-6 WORD ON-SCREEN HEADLINE",
  "stat_big": "-$142 / wk",
  "stat_label": "15ml rush over-pour drift",
  "beats": ["hook sentence", "problem sentence", "solution sentence showing barmx.pages.dev/app.html", "short CTA sentence"]
}}"""}
        ],
        "temperature": 0.7,
        "response_format": {"type": "json_object"},
    }
    for model in ("openai/gpt-oss-120b", "llama-3.1-8b-instant"):
        payload = {"model": model, **payload_base}
        r = subprocess.run(
            ["curl", "-sS", "-X", "POST", "https://api.groq.com/openai/v1/chat/completions",
             "-H", f"Authorization: Bearer {key}", "-H", "Content-Type: application/json", "-d", json.dumps(payload)],
            capture_output=True, text=True, check=True,
        )
        raw = json.loads(r.stdout)
        if "choices" in raw:
            return json.loads(raw["choices"][0]["message"]["content"])
    raise RuntimeError("Groq failed for all models")


def make_lofi_music(path: Path, dur: float):
    sr = 44100
    chords = [
        [220.00, 261.63, 329.63, 392.00],
        [174.61, 220.00, 261.63, 329.63],
        [130.81, 196.00, 246.94, 293.66],
        [196.00, 246.94, 293.66, 329.63],
    ]
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        frames = bytearray()
        for i in range(int(sr * dur)):
            t = i / sr
            chord = chords[int(t / 3.0) % 4]
            lt = t % 3.0
            env = math.sin(min(1.0, lt / 0.25) * math.pi / 2) * math.exp(-lt * 0.45)
            val = sum(math.sin(2 * math.pi * f * t) * 0.17 for f in chord)
            bt = t % 0.75
            kick = math.sin(2 * math.pi * 62 * bt) * math.exp(-bt * 18) * 0.22
            s = max(-0.95, min(0.95, (val * env + kick) * 0.5))
            frames += struct.pack("<h", int(s * 32767))
        wf.writeframes(frames)


async def capture_app_screens():
    try:
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            b = await p.chromium.launch()
            page = await b.new_page(viewport={"width": 430, "height": 932}, device_scale_factor=2)
            await page.goto("https://barmx.pages.dev/app.html", wait_until="networkidle", timeout=25000)
            await page.wait_for_timeout(1200)
            await page.screenshot(path=str(WORK / "app_screen.png"))
            await page.goto("https://barmx.pages.dev/#live-demo", wait_until="networkidle", timeout=25000)
            await page.wait_for_timeout(1000)
            await page.screenshot(path=str(WORK / "demo_screen.png"))
            await b.close()
    except Exception as e:
        print("Playwright fallback:", e)


async def build_tts(beats):
    import edge_tts
    cues, files, cur_t = [], [], 0.0
    for idx, txt in enumerate(beats):
        mp3 = WORK / f"b_{idx}.mp3"
        comm = edge_tts.Communicate(txt, voice="en-US-AndrewMultilingualNeural", rate="+4%")
        await comm.save(str(mp3))
        dur = float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)],
            capture_output=True, text=True, check=True
        ).stdout.strip())
        cues.append((cur_t, cur_t + dur, txt))
        cur_t += dur
        files.append(mp3)
    ct = WORK / "concat.txt"
    ct.write_text("\n".join(f"file '{f}'" for f in files))
    voice = WORK / "voice.mp3"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(ct), "-c", "copy", str(voice)], check=True)
    return voice, cur_t, cues


def verify_media_qa(mp4: Path):
    info = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4)],
        capture_output=True, text=True, check=True,
    ).stdout)
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not v or not a:
        raise RuntimeError("QA FAILED: missing video or audio stream")
    w, h = int(v.get("width", 0)), int(v.get("height", 0))
    dur = float(info.get("format", {}).get("duration", 0))
    if w != W or h != H or dur < 15.0:
        raise RuntimeError(f"QA FAILED: invalid dimensions/duration {w}x{h} {dur:.1f}s")
    vol = subprocess.run(
        ["ffmpeg", "-i", str(mp4), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True,
    ).stderr
    mean_db = -30.0
    for ln in vol.splitlines():
        if "mean_volume:" in ln:
            mean_db = float(ln.split("mean_volume:")[1].split("dB")[0].strip())
    if mean_db < -55.0:
        raise RuntimeError(f"QA FAILED: audio too quiet ({mean_db} dB)")
    qa_summary = f"{w}x{h}, dur={dur:.1f}s, mean_vol={mean_db:.1f} dB, size={mp4.stat().st_size // 1024} KB"
    print(f"QA PASSED: {qa_summary}")
    return qa_summary


def upload_youtube(mp4: Path, title: str):
    data = urllib.parse.urlencode({
        "client_id": os.environ["YOUTUBE_CLIENT_ID"],
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    })
    at = json.loads(subprocess.run(
        ["curl", "-sS", "-X", "POST", "https://oauth2.googleapis.com/token", "-H", "Content-Type: application/x-www-form-urlencoded", "-d", data],
        capture_output=True, text=True, check=True
    ).stdout)["access_token"]
    meta = {
        "snippet": {
            "title": title[:98],
            "description": "Real bar & cafe pour-cost math and bottle inventory tips.\n\nTry BarMX JIGGER free for 2 months: https://barmx.pages.dev/\n\n#barmanagement #bartender #pourcost #barmx #shorts",
            "tags": ["barmanagement", "bartender", "pourcost", "barinventory", "barmx", "shorts"],
            "categoryId": "28",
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
    story = groq_story()
    asyncio.run(capture_app_screens())
    voice, dur, cues = asyncio.run(build_tts(story["beats"]))
    music = WORK / "bg.wav"
    make_lofi_music(music, dur + 1.0)

    f_bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    f_mono = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
    fb = ImageFont.truetype(f_bold, 54)
    fs = ImageFont.truetype(f_bold, 34)
    fm = ImageFont.truetype(f_mono, 26)
    fbig = ImageFont.truetype(f_bold, 110)

    app_img = Image.open(WORK / "app_screen.png").convert("RGB").resize((660, 1260)) if (WORK / "app_screen.png").exists() else None
    demo_img = Image.open(WORK / "demo_screen.png").convert("RGB").resize((660, 1260)) if (WORK / "demo_screen.png").exists() else None

    total_frames = int(math.ceil((dur + 0.5) * FPS))
    cmd = [
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo", "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS), "-i", "-",
        "-i", str(voice), "-i", str(music),
        "-filter_complex", "[1:a]volume=1.0[v];[2:a]lowpass=f=2200,volume=0.22[m];[v][m]amix=inputs=2:duration=first[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", "-shortest", str(OUT_MP4)
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(total_frames):
        t = i / FPS
        img = Image.new("RGB", (W, H), (11, 8, 6))
        d = ImageDraw.Draw(img)
        d.text((72, 72), "BARMX · JIGGER", font=fm, fill=(245, 158, 11))
        if t < dur * 0.45:
            d.text((72, 160), story.get("headline", "BAR POUR-COST MATH")[:26], font=fb, fill=(248, 250, 252))
            d.rounded_rectangle((72, 300, W - 72, 620), radius=28, fill=(32, 18, 18), outline=(239, 68, 68), width=3)
            d.text((112, 345), story.get("stat_big", "-$142 / wk"), font=fbig, fill=(239, 68, 68))
            d.text((112, 500), story.get("stat_label", "15ml rush over-pour drift"), font=fs, fill=(248, 250, 252))
            if demo_img:
                img.paste(demo_img.resize((520, 760)), (280, 660))
        else:
            if app_img:
                d.rounded_rectangle((198, 158, 882, 1442), radius=42, fill=(40, 34, 28), outline=(245, 158, 11), width=4)
                img.paste(app_img, (210, 170))
        sub = next((c[2] for c in cues if c[0] <= t <= c[1] + 0.1), cues[-1][2])
        words, lines, cur = sub.split(), [], ""
        for w in words:
            if len(cur + " " + w) < 34: cur = (cur + " " + w).strip()
            else: lines.append(cur); cur = w
        if cur: lines.append(cur)
        lines = lines[:3]
        bh = 36 + len(lines) * 44
        by = 1540 - bh // 2
        d.rounded_rectangle((64, by, W - 64, by + bh), radius=24, fill=(14, 11, 9), outline=(72, 56, 40), width=2)
        for li, ln in enumerate(lines):
            bb = d.textbbox((0, 0), ln, font=fs)
            d.text((W // 2 - (bb[2] - bb[0]) // 2, by + 18 + li * 44), ln, font=fs, fill=(248, 250, 252))
        try:
            proc.stdin.write(img.tobytes())
        except BrokenPipeError:
            break
    try:
        proc.stdin.close()
    except Exception:
        pass
    proc.wait()

    qa_summary = verify_media_qa(OUT_MP4)
    yt_url = upload_youtube(OUT_MP4, story["title"])
    log_production(story["title"], yt_url, qa_summary)

    tg_tok, tg_chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    subprocess.run([
        "curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{tg_tok}/sendVideo",
        "-F", f"chat_id={tg_chat}", "-F", f"video=@{OUT_MP4}",
        "-F", f"caption=🍹 تم نشر شورتس جديد على قناة BarMX JIGGER:\n{yt_url}\n\n{story['title']}\n✅ {qa_summary}"
    ], check=True)


if __name__ == "__main__":
    main()
