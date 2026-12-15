import asyncio
import json
import os
import random
import subprocess
import time
import urllib.parse
import urllib.request
from PIL import Image, ImageDraw, ImageFont
import edge_tts
from gtts import gTTS

GROQ_KEY = os.environ["GROQ_API_KEY"]
SUPA_URL = "https://gwhwevsjfrqewvoeaquz.supabase.co"
SUPA_KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TG_CHAT = os.environ.get("TELEGRAM_CHAT_ID", "")
YT_CLIENT_ID = os.environ["YOUTUBE_CLIENT_ID"]
YT_CLIENT_SECRET = os.environ["YOUTUBE_CLIENT_SECRET"]
YT_REFRESH_TOKEN = os.environ["YOUTUBE_VIRAL_REFRESH_TOKEN"]

VOICE_A = "en-US-AndrewNeural"
VOICE_B = "en-US-GuyNeural"
WORK_DIR = "/tmp/viral_short"
os.makedirs(WORK_DIR, exist_ok=True)


def http_json(url, method="GET", data=None, headers=None, timeout=30):
    hdrs = {"User-Agent": "BarMX-ViralEngine/1.0"}
    if headers:
        hdrs.update(headers)
    body = json.dumps(data).encode("utf-8") if data is not None else None
    if body:
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        txt = resp.read().decode("utf-8", errors="replace")
        return json.loads(txt) if txt else {}


def generate_script():
    topics = [
        "Why GTA 6 AI NPCs might actually remember every crime you commit",
        "The secret Minecraft physics trick that breaks the game engine",
        "Why modern AAA games feel emptier than 2012 games",
        "How AI anti-cheat catches pro gamers using mouse micro-movements",
        "The creepy reason horror games use fake loading screens",
        "Why speedrunners intentionally crash the game audio to skip levels",
        "The hidden psychology trick mobile games use to make you spend",
        "How one solo indie dev beat billion-dollar studios on Steam",
        "Why open-world maps are secretly smaller than they look",
        "The banned Elden Ring strategy developers had to patch in 24 hours",
        "How AI bots are now pretending to be real teammates in ranked matches",
        "The weird reason PS2 games still feel smoother than some new releases",
        "Why game studios hide secret rooms outside the playable map",
        "How sound designers trick your brain into panicking in boss fights",
        "The 1-line code bug that turned a harmless NPC into an unstoppable boss",
        "Why FPS games secretly help your aim even when you turn aim assist off",
        "How Minecraft seeds can mathematically recreate real-world landmarks",
        "The dark reason battle pass timers are designed around sleep cycles",
    ]
    chosen = random.choice(topics)
    prompt = f"""Write a super punchy, viral 35-45 second English YouTube Short script as a fast two-person debate/banter (Speaker A: curious/skeptical, Speaker B: sharp insider dropping mind-blowing facts).
Topic: {chosen}

Rules:
- 8 to 10 short, punchy dialogue lines total (each line 6 to 13 words max so it sounds fast and natural).
- Line 1 MUST be an explosive 1-second hook that stops scrolling.
- Last line MUST end with a sharp cliffhanger or question for comments ("Drop your take below").
- Also provide 3 distinct vertical 9:16 visual prompts (cinematic neon gaming art, no text in image) and an SEO YouTube Shorts title (<65 chars, include #Shorts).

Return ONLY valid JSON:
{{
  "title": "...",
  "description": "...",
  "visual_prompts": ["...", "...", "..."],
  "lines": [
    {{"speaker": "A", "text": "..."}},
    {{"speaker": "B", "text": "..."}}
  ]
}}"""

    res = http_json(
        "https://api.groq.com/openai/v1/chat/completions",
        method="POST",
        headers={"Authorization": f"Bearer {GROQ_KEY}"},
        data={
            "model": "openai/gpt-oss-120b",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.75,
            "response_format": {"type": "json_object"},
        },
        timeout=35,
    )
    return json.loads(res["choices"][0]["message"]["content"])


def fetch_bg_image(prompt_txt, idx):
    out_path = os.path.join(WORK_DIR, f"bg_{idx}.png")
    seed = random.randint(1000, 999999)
    q = urllib.parse.quote(
        f"{prompt_txt}, vertical 9:16, vibrant neon gaming atmosphere, ultra detailed, no text, no watermark"
    )
    url = f"https://image.pollinations.ai/prompt/{q}?width=1080&height=1920&nologo=true&seed={seed}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = resp.read()
        if len(data) > 10000:
            raw_path = os.path.join(WORK_DIR, f"bg_raw_{idx}.jpg")
            with open(raw_path, "wb") as f:
                f.write(data)
            im = Image.open(raw_path).convert("RGB").resize((1080, 1920))
            im.save(out_path)
            return out_path
    except Exception as e:
        print(f"Procedural neon bg for {idx}: {e}")

    # Rich cyber-neon procedural background (never plain)
    palettes = [
        ((10, 14, 30), (0, 245, 212), (99, 102, 241)),
        ((18, 10, 32), (244, 63, 94), (139, 92, 246)),
        ((8, 22, 26), (56, 189, 248), (16, 185, 129)),
    ]
    base, c1, c2 = palettes[idx % len(palettes)]
    im = Image.new("RGB", (1080, 1920), base)
    draw = ImageDraw.Draw(im)

    # Radial glow
    for r in range(650, 40, -25):
        t = 1 - (r / 650)
        col = tuple(int(base[k] + (c1[k] - base[k]) * t * 0.42) for k in range(3))
        draw.ellipse([540 - r, 760 - r, 540 + r, 760 + r], fill=col)

    # Perspective cyber grid at bottom
    horizon = 1120
    for gx in range(-1200, 2300, 140):
        draw.line([(540, horizon), (gx, 1920)], fill=c2, width=2)
    for gy in range(0, 14):
        y = horizon + int((gy / 13) ** 2 * (1920 - horizon))
        draw.line([(0, y), (1080, y)], fill=c1, width=2)

    # Floating geometric HUD accents
    for k in range(6):
        rx = random.randint(80, 920)
        ry = random.randint(150, 1050)
        sz = random.randint(40, 140)
        draw.rectangle([rx, ry, rx + sz, ry + sz], outline=c1, width=2)

    im.save(out_path)
    return out_path


def find_font(size):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def make_caption_overlay(text, speaker, idx):
    overlay_path = os.path.join(WORK_DIR, f"cap_{idx}.png")
    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = find_font(68)

    words = text.strip().split()
    lines = []
    cur = []
    for w in words:
        test = " ".join(cur + [w])
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] > 900 and cur:
            lines.append(cur)
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(cur)

    accent = (0, 245, 212, 255) if speaker == "B" else (255, 214, 10, 255)
    y_start = 840 - (len(lines) * 45)

    for li, line_words in enumerate(lines):
        widths = [draw.textbbox((0, 0), w + " ", font=font)[2] for w in line_words]
        total_w = sum(widths)
        x = (1080 - total_w) // 2
        y = y_start + li * 88
        for wi, w in enumerate(line_words):
            is_last = li == len(lines) - 1 and wi == len(line_words) - 1
            fill = accent if is_last else (255, 255, 255, 255)
            draw.text((x, y), w, font=font, fill=fill, stroke_width=8, stroke_fill=(0, 0, 0, 255))
            x += widths[wi]

    img.save(overlay_path)
    return overlay_path


async def _edge_save(text, voice, rate, out_mp3):
    comm = edge_tts.Communicate(text, voice, rate=rate)
    await comm.save(out_mp3)


def synth_line(text, speaker, idx):
    out_mp3 = os.path.join(WORK_DIR, f"line_{idx}.mp3")
    voice = VOICE_A if speaker == "A" else VOICE_B
    rate = "+8%" if speaker == "A" else "+11%"

    for attempt in range(2):
        try:
            asyncio.run(_edge_save(text, voice, rate, out_mp3))
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 1000:
                return out_mp3
        except Exception as e:
            print(f"edge-tts attempt {attempt+1} failed: {e}")
            time.sleep(1.2)

    # Reliable gTTS fallback with distinct pitch/speed per speaker
    raw_mp3 = os.path.join(WORK_DIR, f"line_raw_{idx}.mp3")
    tld = "com" if speaker == "A" else "co.uk"
    gTTS(text=text, lang="en", tld=tld).save(raw_mp3)
    tempo = "1.18" if speaker == "A" else "1.24"
    subprocess.run(
        ["ffmpeg", "-y", "-i", raw_mp3, "-filter:a", f"atempo={tempo}", out_mp3],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return out_mp3


def get_duration(path):
    res = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            path,
        ]
    ).decode().strip()
    return float(res)


def build_video(script_data):
    lines = script_data["lines"][:10]
    prompts = script_data.get("visual_prompts") or [
        "futuristic gaming setup neon",
        "cyberpunk city night",
        "glowing AI neural core",
    ]
    bgs = [fetch_bg_image(prompts[i % len(prompts)], i) for i in range(3)]

    seg_paths = []
    for i, item in enumerate(lines):
        speaker = item.get("speaker", "A")
        text = item.get("text", "").strip()
        if not text:
            continue
        mp3 = synth_line(text, speaker, i)
        dur = max(1.4, get_duration(mp3) + 0.12)
        cap_png = make_caption_overlay(text, speaker, i)
        bg_png = bgs[i % len(bgs)]
        seg_mp4 = os.path.join(WORK_DIR, f"seg_{i}.mp4")

        frames = int(dur * 30) + 2
        zoom_expr = (
            "min(zoom+0.0014,1.16)"
            if i % 2 == 0
            else "if(lte(zoom,1.0),1.13,max(1.0,zoom-0.0014))"
        )
        fc = (
            f"[0:v]scale=1200:2133,zoompan=z='{zoom_expr}':d={frames}:s=1080x1920:fps=30,"
            f"eq=brightness=-0.06:contrast=1.10[bg];"
            f"[bg][1:v]overlay=0:0:shortest=1[v]"
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-loop",
                "1",
                "-i",
                bg_png,
                "-loop",
                "1",
                "-i",
                cap_png,
                "-i",
                mp3,
                "-filter_complex",
                fc,
                "-map",
                "[v]",
                "-map",
                "2:a",
                "-t",
                f"{dur:.2f}",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                seg_mp4,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        seg_paths.append(seg_mp4)

    concat_txt = os.path.join(WORK_DIR, "concat.txt")
    with open(concat_txt, "w") as f:
        for p in seg_paths:
            f.write(f"file '{p}'\n")

    final_mp4 = os.path.join(WORK_DIR, "viral_final.mp4")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            concat_txt,
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "21",
            "-af",
            "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            final_mp4,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return final_mp4


def upload_youtube(video_path, title, description):
    tok_data = urllib.parse.urlencode(
        {
            "client_id": YT_CLIENT_ID,
            "client_secret": YT_CLIENT_SECRET,
            "refresh_token": YT_REFRESH_TOKEN,
            "grant_type": "refresh_token",
        }
    ).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=tok_data, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        access_token = json.loads(r.read().decode())["access_token"]

    meta = json.dumps(
        {
            "snippet": {
                "title": title[:95],
                "description": description + "\n\n#Shorts #Gaming #AI",
                "categoryId": "20",
            },
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
        }
    ).encode("utf-8")

    init_req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=meta,
        method="POST",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
        },
    )
    with urllib.request.urlopen(init_req, timeout=30) as r:
        upload_url = r.headers["Location"]

    with open(video_path, "rb") as f:
        video_bytes = f.read()

    up_req = urllib.request.Request(
        upload_url,
        data=video_bytes,
        method="PUT",
        headers={"Content-Type": "video/mp4", "Content-Length": str(len(video_bytes))},
    )
    with urllib.request.urlopen(up_req, timeout=180) as r:
        res = json.loads(r.read().decode())
    vid = res["id"]
    return f"https://youtube.com/shorts/{vid}"


def notify_and_log(title, yt_url, lines=None):
    try:
        http_json(
            f"{SUPA_URL}/rest/v1/production_ledger",
            method="POST",
            headers={
                "apikey": SUPA_KEY,
                "Authorization": f"Bearer {SUPA_KEY}",
                "Prefer": "return=minimal",
            },
            data={
                "department": "الإنتاج",
                "agent_id": "media-viral-gaming",
                "project": "viral_gaming",
                "task_title": f"نشر شورتس Refaiy gaming: {title}",
                "research_notes": yt_url,
                "metrics": {"url": yt_url},
                "cost_usd": 0,
                "revenue_usd": 0,
                "status": "published",
            },
        )
    except Exception as e:
        print("Ledger log warning:", e)

    if TG_TOKEN and TG_CHAT:
        script_text = ""
        if lines:
            formatted = "\n".join(f"{ln.get('speaker', 'A')}: {ln.get('text', '')}" for ln in lines)
            script_text = f"\n\n📝 Script:\n{formatted}"
        msg = f"🎮 Viral Short Published (@refaiygaming2027)\n{title}\n{yt_url}{script_text}"
        try:
            http_json(
                f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
                method="POST",
                data={
                    "chat_id": TG_CHAT,
                    "text": msg[:4000],
                },
            )
        except Exception as e:
            print("Telegram warning:", e)


if __name__ == "__main__":
    script = generate_script()
    print("TITLE:", script["title"])
    mp4 = build_video(script)
    print("VIDEO_DUR:", get_duration(mp4))
    url = upload_youtube(mp4, script["title"], script.get("description", ""))
    print("PUBLISHED:", url)
    notify_and_log(script["title"], url, script.get("lines", []))
