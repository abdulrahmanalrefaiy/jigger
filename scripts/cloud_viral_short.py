#!/usr/bin/env python3
"""
Refaiy Gaming V3 — High-Res Viral Gaming Shorts (1080x1920, 30 FPS)
- Strict deduplication against Supabase production_ledger (project in gaming/viral_gaming)
- Unique per-beat neon gaming scenes (Flux + LANCZOS + CRF 19)
- Fast two-speaker debate/banter with natural reactions, explosive 1-second hook & arcade/whoosh SFX
- Consumes approved gaming research rows and updates agent_roster
"""
import asyncio
import base64
import datetime
import io
import json
import math
import os
import random
import re
import struct
import subprocess
import time
import urllib.parse
import urllib.error
import urllib.request
import wave
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageStat
from media_metadata import DuplicateMetadataError, finalize_metadata, history_entry, prompt_guidance
import edge_tts
from gtts import gTTS

GROQ_KEY = os.environ["GROQ_API_KEY"]
AI_W, AI_H = 576, 1024
ai_images_ok = 0
fallback_count = 0
total_scenes = 0
SUPA_URL = "https://gwhwevsjfrqewvoeaquz.supabase.co"
SUPA_KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TG_CHAT = os.environ.get("TELEGRAM_CHAT_ID", "")
YT_CLIENT_ID = os.environ["YOUTUBE_CLIENT_ID"]
YT_CLIENT_SECRET = os.environ["YOUTUBE_CLIENT_SECRET"]
YT_REFRESH_TOKEN = os.environ["YOUTUBE_VIRAL_REFRESH_TOKEN"]

VOICE_A = "en-US-AndrewNeural"
VOICE_B = "en-US-AvaNeural"
WORK_DIR = "/tmp/viral_short"
os.makedirs(WORK_DIR, exist_ok=True)


def require_ai_images():
    if total_scenes == 0:
        raise RuntimeError("No scenes generated")
    if fallback_count or ai_images_ok < total_scenes:
        raise RuntimeError(f"ABORT UPLOAD: visual QA failed (ai_images_ok={ai_images_ok}/{total_scenes}, fallback_count={fallback_count})")


TOPICS = [
    "Why GTA 6 NPC AI will react to your outfit, car, and crime history",
    "The hidden Fortnite map setting pros toggle for instant FPS and visibility",
    "Why Valorant players are switching to this bizarre crosshair setting in 2026",
    "The Minecraft bedrock glitch players used to build an unbreakable vault",
    "How CS2 sub-tick servers secretly decide who wins a 50-50 gunfight",
    "The Roblox game secretly making more daily traffic than major AAA releases",
    "Why Call of Duty Warzone audio footsteps disappear in certain buildings",
    "The Elden Ring boss attack frame designed to trick your dodge timing",
    "How Apex Legends movement tech breaks hitboxes at high ping",
    "Why EA FC scripted-feeling momentum shifts happen in the final 10 minutes",
    "The Cyberpunk 2077 hidden quest trigger most players walk right past",
    "Why GTA 6 weather physics could change every high-speed police chase",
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


def http_json(url, method="GET", data=None, headers=None, timeout=30):
    hdrs = {"User-Agent": "BarMX-ViralEngine/3.0"}
    if headers:
        hdrs.update(headers)
    body = json.dumps(data).encode("utf-8") if data is not None else None
    if body:
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        txt = resp.read().decode("utf-8", errors="replace")
        return json.loads(txt) if txt else {}


def normalize_words(txt):
    cleaned = re.sub(r"[^\w\s]", " ", txt.lower())
    return {w for w in cleaned.split() if len(w) > 2}


def is_similar(candidate, published_list):
    c_words = normalize_words(candidate)
    if not c_words:
        return False
    for prev in published_list:
        p_words = normalize_words(prev)
        if not p_words:
            continue
        overlap = len(c_words & p_words) / max(1, min(len(c_words), len(p_words)))
        if overlap >= 0.45:
            return True
    return False


def fetch_published_history():
    try:
        rows = http_json(
            f"{SUPA_URL}/rest/v1/production_ledger?project=in.(gaming,viral_gaming)&status=eq.published&select=task_title,research_notes,metrics&order=id.desc&limit=1000",
            headers={"apikey": SUPA_KEY, "Authorization": f"Bearer {SUPA_KEY}"},
        )
        if isinstance(rows, list):
            return [history_entry(r) for r in rows]
        raise RuntimeError("Supabase published-history response was not a list")
    except Exception as e:
        raise RuntimeError(f"Unable to load published metadata history: {e}") from e


def mark_research_consumed(row_id):
    if not row_id:
        return
    try:
        http_json(
            f"{SUPA_URL}/rest/v1/production_ledger?id=eq.{row_id}",
            method="PATCH",
            headers={"apikey": SUPA_KEY, "Authorization": f"Bearer {SUPA_KEY}", "Prefer": "return=minimal"},
            data={"status": "consumed"},
        )
    except Exception:
        pass


def select_fresh_topic(published_list):
    try:
        rows = http_json(
            f"{SUPA_URL}/rest/v1/production_ledger?project=in.(gaming,viral_gaming)&department=eq.%D8%A7%D9%84%D8%A3%D8%A8%D8%AD%D8%A7%D8%AB&status=eq.approved&order=id.desc&limit=10",
            headers={"apikey": SUPA_KEY, "Authorization": f"Bearer {SUPA_KEY}"},
        )
        if isinstance(rows, list):
            for row in rows:
                notes = (row.get("research_notes") or "").strip()
                if notes and not is_similar(notes, published_list):
                    print(f"Using fresh approved gaming research #{row.get('id')}: {notes[:80]}")
                    return notes, row.get("id")
    except Exception as e:
        print("approved gaming lookup warning:", e)

    fresh = [t for t in TOPICS if not is_similar(t, published_list)]
    pool = fresh if fresh else TOPICS
    chosen = random.choice(pool)
    print(f"Selected fresh gaming topic: {chosen[:80]}")
    return chosen, None


def generate_script(chosen, published_list, attempt=0):
    recent = " | ".join(p.split("|")[0][:55] for p in published_list[:10])
    _gi = __import__("growth_intel").safe_growth_prompt("gaming")
    prompt = f"""{_gi}Write a razor-sharp, high-retention 35-45 second English YouTube Short for **Refaiy Gaming (AI Gaming & Hidden Game Mechanics)** as a fast two-speaker banter:
- Speaker A: sharp skeptical gamer asking what everyone is thinking.
- Speaker B: knowledgeable game-tech insider explaining the REAL mechanic clearly without jargon dumps.
Topic: {chosen}
DO NOT repeat any of these recently published titles: [{recent}]

Retention Arc (8 to 10 lines total, 6 to 14 words each):
1. Lines 1-2 (0-5s Hook): pattern-interrupt claim or surprising question that stops scrolling IMMEDIATELY (no greetings, no "Did you know").
2. Lines 3-4 (5-14s Doubt): Speaker A pushes back skeptically so the viewer feels heard.
3. Lines 5-7 (14-30s The Real Mechanic): break down ONE concrete game design, AI, physics, sound, or psychology mechanism in plain visual words.
4. Line 8 (30-37s The Twist / Player Impact): why this secretly changes how you play or feel in-game.
5. Lines 9-10 (37-42s Polarizing Closer): sharp question that forces gamers to debate in the comments.

Accuracy & Quality Rules:
- Only words spoken aloud in "text" — NO stage directions, NO speaker labels, NO emojis, NO hashtags in spoken lines.
- NO fake stats, NO invented patch version numbers, NO fabricated developer quotes, and never state unconfirmed rumors as guaranteed facts (frame upcoming titles clearly as "reported" or "design theory").
- Add a single "visual_anchor" (1 sentence describing the exact game world, lighting palette, camera style, and main subject) so all 5 scenes feel like one cohesive movie trailer.
- Provide 5 distinct vertical 9:16 "visual_prompts" built around that SAME visual_anchor (1: wide establishing world, 2: over-the-shoulder action, 3: rim-lit close-up, 4: macro UI/controller/physics detail, 5: dramatic wide finale). Unreal Engine 5 cinematic lighting, NO text, NO logos, NO watermarks.
- SEO YouTube Shorts title (<65 chars, #Shorts).
- {prompt_guidance("viral_gaming")}

Return ONLY valid JSON:
{{
  "title": "...",
  "description": "...",
  "visual_anchor": "...",
  "visual_prompts": ["...", "...", "...", "...", "..."],
  "lines": [
    {{"speaker": "A", "text": "..."}},
    {{"speaker": "B", "text": "..."}}
  ]
}}"""

    last_err = None
    for model in ("openai/gpt-oss-120b", "openai/gpt-oss-120b", "openai/gpt-oss-20b"):
        try:
            res = http_json(
                "https://api.groq.com/openai/v1/chat/completions",
                method="POST",
                headers={"Authorization": f"Bearer {GROQ_KEY}"},
                data={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.58,
                    "response_format": {"type": "json_object"},
                },
                timeout=40,
            )
            content = (res["choices"][0]["message"]["content"] or "").strip()
            content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.IGNORECASE | re.DOTALL).strip()
            script = json.loads(content)
            try:
                script["title"], script["description"] = finalize_metadata(
                    "viral_gaming", script.get("title"), script.get("description"), chosen, published_list
                )
                return script
            except DuplicateMetadataError as error:
                if attempt >= 2:
                    raise
                print("Regenerating duplicate gaming metadata:", error)
                history = list(published_list)
                history.insert(0, f"TITLE: {error.title}\nDESCRIPTION: {error.description}")
                return generate_script(chosen, history, attempt + 1)
        except Exception as e:
            last_err = e
            print(f"Gaming Groq {model} error:", e)
            time.sleep(2.0)
    raise RuntimeError(f"Gaming Groq failed: {last_err}")


def make_gaming_bed(path, dur):
    """Energetic subtle dark-synth bass pulse + atmospheric room texture."""
    sr = 44100
    notes = [55.0, 55.0, 65.41, 73.42]
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(int(sr * dur)):
            t = i / sr
            freq = notes[int(t / 1.5) % len(notes)]
            beat = t % 0.375
            pulse = math.sin(2 * math.pi * freq * t) * math.exp(-beat * 6.5) * 0.24
            sub = math.sin(2 * math.pi * (freq * 2) * t) * 0.06
            s = max(-0.9, min(0.9, (pulse + sub) * 0.65))
            frames += struct.pack("<h", int(s * 32767))
        wf.writeframes(frames)


def make_pop_whoosh(path, dur=0.22):
    sr = 44100
    lp = 0.0
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(int(sr * dur)):
            t = i / sr
            lp = lp * 0.8 + (random.random() * 2 - 1) * 0.2
            env = math.sin(math.pi * (t / dur))
            pop = math.sin(2 * math.pi * (240 + 480 * (t / dur)) * t) * 0.12 * env
            s = max(-0.9, min(0.9, lp * 0.22 * env + pop))
            frames += struct.pack("<h", int(s * 32767))
        wf.writeframes(frames)


def try_huggingface_flux_fallback(prompt, out_path):
    import urllib.parse, random
    token = os.environ.get("HF_TOKEN", "").strip()
    if token:
        try:
            req = urllib.request.Request(
                "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell",
                data=json.dumps({
                    "inputs": prompt,
                    "parameters": {"width": AI_W, "height": AI_H, "num_inference_steps": 4},
                }).encode("utf-8"),
                method="POST",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                    "Accept": "image/png",
                },
            )
            with urllib.request.urlopen(req, timeout=120) as response:
                image_bytes = response.read()
            image = Image.open(io.BytesIO(image_bytes))
            image.verify()
            image = __import__("PIL.ImageOps", fromlist=["ImageOps"]).fit(Image.open(io.BytesIO(image_bytes)).convert("RGB"), (1080, 1920), method=Image.Resampling.LANCZOS)
            if max(ImageStat.Stat(image).stddev) <= 8.0:
                raise RuntimeError("generated image is nearly blank")
            image.save(out_path, format="PNG")
            print("Using Hugging Face FLUX.1-schnell image fallback")
            return True
        except Exception as error:
            print(f"Hugging Face FLUX.1-schnell image fallback failed: {type(error).__name__}: {error}")
    else:
        print("HF_TOKEN is unset; trying Pollinations AI fallback")

    _dedup = globals().setdefault("_USED_IMG_HASHES", set())
    import hashlib as _hl
    for attempt in range(3):
        try:
            seed = random.randint(1000, 999999)
            q = urllib.parse.quote(prompt[:420])
            try:
                from pixabay_photo import fetch_pixabay_photo
                if fetch_pixabay_photo(prompt, out_path, orientation='vertical', seed=locals().get('seed', 0)):
                    return True
            except Exception as _pe:
                print(f'[pixabay_photo] skip: {_pe}')
            url = f"https://image.pollinations.ai/prompt/{q}?width=1024&height=1792&nologo=true&seed={seed}"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=90) as response:
                image_bytes = response.read()
            h = _hl.sha256(image_bytes).hexdigest()
            if h in _dedup:
                raise RuntimeError("duplicate image hash detected")
            image = Image.open(io.BytesIO(image_bytes))
            image.verify()
            image = __import__("PIL.ImageOps", fromlist=["ImageOps"]).fit(Image.open(io.BytesIO(image_bytes)).convert("RGB"), (1080, 1920), method=Image.Resampling.LANCZOS)
            if max(ImageStat.Stat(image).stddev) <= 10.0:
                raise RuntimeError("generated image is nearly blank")
            _dedup.add(h)
            image.save(out_path, format="PNG")
            print(f"Using unique HD Pollinations AI image (seed={seed})")
            return True
        except Exception as error:
            print(f"Pollinations AI attempt {attempt + 1}/2 failed: {type(error).__name__}: {error}")
    return False


def fetch_bg_image(prompt_txt, idx):
    global ai_images_ok, fallback_count, total_scenes
    total_scenes += 1
    out_path = os.path.join(WORK_DIR, f"bg_{idx}.png")
    shot_direction = (
        "atmospheric wide establishing shot of a neon cyberpunk game world",
        "intimate medium over-the-shoulder gamer view",
        "dramatic emotional character close-up with neon rim lighting",
        "kinetic macro gameplay detail with cinematic depth",
        "poetic wide neon sunset or night finale",
    )[idx % 5]
    prompt = (
        f"{shot_direction}, {prompt_txt}, high-contrast neon cyberpunk, "
        "Unreal Engine 5 cinematic keyframe, tailored to this story beat, volumetric lighting, "
        "ultra detailed, vertical 9:16, no text, no watermark"
    )
    account_id = os.environ.get("CF_ACCOUNT_ID", "").strip() or "09a4324bba731015c6b0a634a8af754c"
    api_token = os.environ.get("CF_API_TOKEN", "").strip()
    if not api_token:
        last_error = "CF_ACCOUNT_ID or CF_API_TOKEN is missing"
        print(f"Cloudflare Workers AI unavailable: {last_error}")
    else:
        url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
        if "no deformed hands" not in prompt.lower():
            prompt = prompt + ", dramatic wide composition, crisp lighting, no deformed hands, no text, no watermark"
        payload = json.dumps({"prompt": prompt, "steps": 4}).encode("utf-8")
        last_error = "Cloudflare Workers AI returned no usable image"
        for attempt in range(2):
            http_status = None
            body = b""
            try:
                req = urllib.request.Request(
                    url, data=payload, method="POST",
                    headers={"Authorization": f"Bearer {api_token}", "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(req, timeout=90) as response:
                    http_status = response.status
                    body = response.read()
                    content_type = response.headers.get("Content-Type", "").lower()
                if content_type.startswith("image/") or body.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF8")) or body[8:12] == b"WEBP":
                    image_bytes = body
                else:
                    data = json.loads(body.decode("utf-8"))
                    encoded = ((data.get("result") or {}).get("image") if isinstance(data, dict) else None)
                    if not encoded:
                        raise RuntimeError(f"Cloudflare response did not contain result.image: {data}")
                    if encoded.startswith("data:") and "," in encoded:
                        encoded = encoded.split(",", 1)[1]
                    image_bytes = base64.b64decode(encoded, validate=True)
                im = Image.open(io.BytesIO(image_bytes))
                im.verify()
                im = ImageOps.fit(
                    Image.open(io.BytesIO(image_bytes)).convert("RGB"),
                    (1080, 1920),
                    method=Image.Resampling.LANCZOS,
                )
                if max(ImageStat.Stat(im).stddev) > 8.0:
                    im.save(out_path, format="PNG")
                    ai_images_ok += 1
                    return out_path
                last_error = "Cloudflare Workers AI image was nearly blank (HTTP 200)"
                print('Cloudflare Workers AI HTTP 200 error JSON: {"error":"image is blank or nearly blank"}')
            except urllib.error.HTTPError as e:
                response_error = e.read().decode("utf-8", errors="replace")
                try:
                    error_json = json.loads(response_error)
                except json.JSONDecodeError:
                    error_json = response_error
                print(f"Cloudflare Workers AI HTTP {e.code} error JSON: {json.dumps(error_json, ensure_ascii=False)}")
                last_error = f"HTTP {e.code}: {response_error}"
            except Exception as e:
                last_error = f"{type(e).__name__}: {e}"
                try:
                    error_json = json.loads(body.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    error_json = {"error": last_error}
                print(f"Cloudflare Workers AI HTTP {http_status or 'unavailable'} error JSON: {json.dumps(error_json, ensure_ascii=False)}")
            print(f"Cloudflare Workers AI attempt {attempt + 1}/2 failed for scene {idx}: {last_error}")
    if try_huggingface_flux_fallback(prompt, out_path):
        ai_images_ok += 1
        return out_path
    fallback_count += 1
    print(f"Using procedural gaming background after Cloudflare Workers AI failures: {last_error}")

    palettes = [
        ((10, 14, 30), (0, 245, 212), (99, 102, 241)),
        ((18, 10, 32), (244, 63, 94), (139, 92, 246)),
        ((8, 22, 26), (56, 189, 248), (16, 185, 129)),
    ]
    base, c1, c2 = palettes[idx % len(palettes)]
    im = Image.new("RGB", (1080, 1920), base)
    draw = ImageDraw.Draw(im)
    for r in range(650, 40, -25):
        t = 1 - (r / 650)
        col = tuple(int(base[k] + (c1[k] - base[k]) * t * 0.42) for k in range(3))
        draw.ellipse([540 - r, 760 - r, 540 + r, 760 + r], fill=col)
    horizon = 1120
    for gx in range(-1200, 2300, 140):
        draw.line([(540, horizon), (gx, 1920)], fill=c2, width=2)
    for gy in range(0, 14):
        y = horizon + int((gy / 13) ** 2 * (1920 - horizon))
        draw.line([(0, y), (1080, y)], fill=c1, width=2)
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
    for y in range(1180, 1920):
        alpha = int(125 * (y - 1180) / 740)
        draw.line((0, y, 1080, y), fill=(2, 5, 14, alpha), width=1)
    words = text.strip().split()[:13]
    lines, font = [], find_font(68)
    for size in range(68, 39, -4):
        font = find_font(size)
        lines, cur = [], []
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
        if len(lines) <= 3:
            break
    if len(lines) > 3:
        raise ValueError(f"Gaming caption cannot fit three safe lines: {text}")
    accent = (0, 245, 212, 255) if speaker == "B" else (255, 214, 10, 255)
    y_start = 840 - (len(lines) * 45)
    pill = "SPEAKER B" if speaker == "B" else "SPEAKER A"
    pill_font = find_font(28)
    pill_box = draw.textbbox((0, 0), pill, font=pill_font)
    pill_width = pill_box[2] - pill_box[0] + 52
    pill_x = (1080 - pill_width) // 2
    draw.rounded_rectangle((pill_x, 1040, pill_x + pill_width, 1098), radius=29, fill=(accent[0], accent[1], accent[2], 58), outline=accent, width=2)
    draw.text((pill_x + 26, 1054), pill, font=pill_font, fill=(255, 255, 255, 255))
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
    from thumb_and_audio_utils import sanitize_tts_text
    comm = edge_tts.Communicate(sanitize_tts_text(text, is_arabic=False), voice, rate=rate)
    await comm.save(out_mp3)


def synth_line(text, speaker, idx):
    out_mp3 = os.path.join(WORK_DIR, f"line_{idx}.mp3")
    try:
        from studio_engine import try_studio_voice
        if try_studio_voice(text, out_mp3, "gaming"): return out_mp3
    except Exception: pass
    try:
        from kokoro_tts import try_kokoro_voice
        _kv = "am_adam" if speaker == "A" else "af_heart"
        from emotion_director import get_kokoro_speed
        _emo, _ks = get_kokoro_speed(text, base_speed=1.06)
        print(f"[emo] gaming={_emo} speed={_ks}")
        if try_kokoro_voice(text, out_mp3, voice=_kv, speed=_ks):
            return out_mp3
    except Exception: pass
    voice = VOICE_A if speaker == "A" else VOICE_B
    from emotion_director import get_edge_prosody
    _emo, rate, _ep = get_edge_prosody(text, is_arabic=False, default_rate="+5%" if speaker == "A" else "+7%")
    for attempt in range(2):
        try:
            asyncio.run(_edge_save(text, voice, rate, out_mp3))
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 1000:
                return out_mp3
        except Exception as e:
            print(f"edge-tts attempt {attempt + 1} failed: {e}")
            time.sleep(1.2)
    raw_mp3 = os.path.join(WORK_DIR, f"line_raw_{idx}.mp3")
    tld = "com" if speaker == "A" else "co.uk"
    gTTS(text=text, lang="en", tld=tld).save(raw_mp3)
    tempo = "1.18" if speaker == "A" else "1.24"
    subprocess.run(
        ["ffmpeg", "-y", "-i", raw_mp3, "-filter:a", f"atempo={tempo}", out_mp3],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return out_mp3


def get_duration(path):
    res = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", path]
    ).decode().strip()
    return float(res)


def audio_crossfade_graph(segment_count):
    filters = []
    current = "1:a"
    for input_idx in range(2, segment_count + 1):
        output = f"xf{input_idx}"
        filters.append(f"[{current}][{input_idx}:a]acrossfade=d=0.25:c1=tri:c2=tri[{output}]")
        current = output
    filters.append(f"[{current}]loudnorm=I=-16:TP=-1.5:LRA=11[master]")
    return ";".join(filters)




def fetch_pixabay_broll(query, out_mp4, idx=0, min_w=1080):
    import os, json, urllib.request, urllib.parse
    from pathlib import Path
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        return False
    out_p = Path(out_mp4)
    if out_p.exists() and out_p.stat().st_size > 100_000:
        return True
    try:
        url = f"https://pixabay.com/api/videos/?key={urllib.parse.quote(key)}&q={urllib.parse.quote(query)}&per_page=8&safesearch=true"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            hits = json.loads(r.read().decode("utf-8")).get("hits") or []
        if not hits:
            return False
        pick = hits[idx % len(hits)].get("videos") or {}
        vurl = ""
        for tier in ("large", "medium", "small"):
            cand = pick.get(tier) or {}
            if cand.get("url") and int(cand.get("width") or 0) >= min_w:
                vurl = cand["url"]
                break
        if not vurl:
            vurl = (pick.get("medium") or pick.get("small") or {}).get("url", "")
        if not vurl:
            return False
        vreq = urllib.request.Request(vurl, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(vreq, timeout=45) as vr:
            data = vr.read()
        if len(data) < 100_000:
            return False
        out_p.write_bytes(data)
        print(f"Pixabay B-roll OK ({query}): {len(data)} bytes")
        return True
    except Exception as e:
        print(f"Pixabay B-roll skipped ({query}): {e}")
        return False

def make_ambient_particles_mp4(out_mp4, w, h, fps=24, dur=6.0, rgb=(255, 208, 128), count=28, seed=7):
    import math, random, subprocess
    from PIL import Image, ImageDraw, ImageFilter
    rng = random.Random(seed)
    total_frames = max(12, int(round(fps * dur)))
    pts = [(rng.random()*w, rng.random()*h, rng.uniform(2.5,9.0), rng.randint(1,2), rng.uniform(0,math.tau), rng.uniform(8,26), rng.uniform(0.30,0.88)) for _ in range(count)]
    sw, sh = max(320, w//3), max(180, h//3)
    cmd = ["ffmpeg","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{sw}x{sh}","-r",str(fps),"-i","-","-vf",f"scale={w}:{h}:flags=lanczos","-c:v","libx264","-preset","veryfast","-crf","18","-pix_fmt","yuv420p",str(out_mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for f in range(total_frames):
        t = f / total_frames
        im = Image.new("RGB", (sw, sh), (0, 0, 0))
        dr = ImageDraw.Draw(im)
        for x0, y0, rad, loops, phase, amp, alpha in pts:
            yy = ((y0 - t*loops*h) % h) / 3.0
            xx = ((x0 + math.sin(t*math.tau + phase)*amp) % w) / 3.0
            rr = max(1.2, rad / 3.0)
            k = alpha * (0.65 + 0.35*math.sin(t*math.tau*2 + phase))
            dr.ellipse((xx-rr, yy-rr, xx+rr, yy+rr), fill=(int(rgb[0]*k), int(rgb[1]*k), int(rgb[2]*k)))
        proc.stdin.write(im.filter(ImageFilter.GaussianBlur(1.6)).tobytes())
    proc.stdin.close(); proc.wait()



def make_ambient_particles_mp4(out_mp4, w, h, fps=24, dur=6.0, rgb=(255, 208, 128), count=28, seed=7):
    import math, random, subprocess
    from PIL import Image, ImageDraw, ImageFilter
    rng = random.Random(seed)
    total_frames = max(12, int(round(fps * dur)))
    pts = [(rng.random()*w, rng.random()*h, rng.uniform(2.5,9.0), rng.randint(1,2), rng.uniform(0,math.tau), rng.uniform(8,26), rng.uniform(0.30,0.88)) for _ in range(count)]
    sw, sh = max(320, w//3), max(180, h//3)
    cmd = ["ffmpeg","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{sw}x{sh}","-r",str(fps),"-i","-","-vf",f"scale={w}:{h}:flags=lanczos","-c:v","libx264","-preset","veryfast","-crf","18","-pix_fmt","yuv420p",str(out_mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for f in range(total_frames):
        t = f / total_frames
        im = Image.new("RGB", (sw, sh), (0, 0, 0))
        dr = ImageDraw.Draw(im)
        for x0, y0, rad, loops, phase, amp, alpha in pts:
            yy = ((y0 - t*loops*h) % h) / 3.0
            xx = ((x0 + math.sin(t*math.tau + phase)*amp) % w) / 3.0
            rr = max(1.2, rad / 3.0)
            k = alpha * (0.65 + 0.35*math.sin(t*math.tau*2 + phase))
            dr.ellipse((xx-rr, yy-rr, xx+rr, yy+rr), fill=(int(rgb[0]*k), int(rgb[1]*k), int(rgb[2]*k)))
        proc.stdin.write(im.filter(ImageFilter.GaussianBlur(1.6)).tobytes())
    proc.stdin.close(); proc.wait()


def build_video(script_data):
    lines = script_data["lines"][:10]
    anchor = (script_data.get("visual_anchor") or "").strip()
    prompts = script_data.get("visual_prompts") or [
        "futuristic gaming setup neon",
        "cyberpunk city night",
        "glowing AI neural core",
        "esports arena glowing stage",
        "dark horror hallway flashlight",
    ]
    bgs = [fetch_bg_image(prompts[i % len(prompts)], i) for i in range(min(5, max(3, len(prompts))))]

    bed_wav = os.path.join(WORK_DIR, "gaming_bed.wav")
    make_gaming_bed(bed_wav, 60.0)
    sfx_wav = os.path.join(WORK_DIR, "pop_whoosh.wav")
    make_pop_whoosh(sfx_wav)

    seg_paths = []
    for i, item in enumerate(lines):
        speaker = item.get("speaker", "A")
        text = item.get("text", "").strip()
        if not text:
            continue
        mp3 = synth_line(text, speaker, i)
        dur = max(1.4, get_duration(mp3) + 0.14)
        cap_png = make_caption_overlay(text, speaker, i)
        particles_mp4 = os.path.join(WORK_DIR, "gaming_particles.mp4")
        if not os.path.exists(particles_mp4):
            make_ambient_particles_mp4(particles_mp4, 1080, 1920, fps=30, dur=5.0, rgb=(56, 224, 255), count=32, seed=41)
        bg_png = bgs[(i // 2) % len(bgs)]
        px_queries = ["neon gaming setup", "cyberpunk city night", "gaming keyboard neon", "arcade neon"]
        px_mp4 = os.path.join(WORK_DIR, f"px_game_{i}.mp4")
        use_px = fetch_pixabay_broll(px_queries[i % len(px_queries)], px_mp4, i, min_w=1080)
        seg_mp4 = os.path.join(WORK_DIR, f"seg_{i}.mp4")

        frames = int(dur * 30) + 2
        zoom_expr = f"1+0.055*on/{max(2, frames)}"
        _bg = f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1,fade=t=in:st=0:d=0.22," if use_px else f"[0:v]scale=3240:5760:flags=lanczos,zoompan=z='{zoom_expr}':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,"
        fc = (
            _bg +
            f"eq=brightness=0.0:contrast=1.12,unsharp=5:5:0.45:5:5:0.0[bg];"
            f"[bg]format=yuv420p[bgf];[bgf]format=gbrp[bgfr];[5:v]format=gbrp[p5r];[bgfr][p5r]blend=all_mode=screen:all_opacity=0.42:shortest=1,format=yuv420p[bg_fx];[bg_fx][1:v]overlay=0:0:shortest=1[v0];color=c=0x06b6d4:s=1080x9:r=30:d={dur:.2f}[bar];[v0][bar]overlay=x='-w+(w*t/{max(0.5, dur):.2f})':y=H-14:shortest=1[v];"
            f"[2:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[sp0][key];"
            f"[sp0]highpass=f=70,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[sp];"
            f"[3:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=0.18[bed0];"
            f"[bed0][key]sidechaincompress=threshold=0.03:ratio=4.0:attack=15:release=300:makeup=1.2[bed];"
            f"[4:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=0.38[sfx];"
            f"[sp][bed][sfx]amix=inputs=3:duration=first:normalize=0[a]"
        )
        subprocess.run(
            [
                "ffmpeg", "-y",
                *(["-stream_loop", "-1", "-i", px_mp4] if use_px else ["-i", bg_png]),
                "-loop", "1", "-i", cap_png,
                "-i", mp3,
                "-stream_loop", "-1", "-i", bed_wav,
                "-i", sfx_wav,
                "-stream_loop", "-1", "-i", particles_mp4,
                "-filter_complex", fc,
                "-map", "[v]", "-map", "[a]", "-t", f"{dur:.2f}",
                "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-tune", "grain", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", seg_mp4,
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        seg_paths.append(seg_mp4)

    concat_txt = os.path.join(WORK_DIR, "concat.txt")
    with open(concat_txt, "w") as f:
        for p in seg_paths:
            f.write(f"file '{p}'\n")

    final_mp4 = os.path.join(WORK_DIR, "viral_final.mp4")
    final_cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt]
    for segment in seg_paths:
        final_cmd.extend(["-i", segment])
    final_cmd.extend([
        "-filter_complex", audio_crossfade_graph(len(seg_paths)),
        "-map", "0:v:0", "-map", "[master]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", final_mp4,
    ])
    subprocess.run(final_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return final_mp4


def upload_youtube(video_path, title, description):
    tok_data = urllib.parse.urlencode({
        "client_id": YT_CLIENT_ID,
        "client_secret": YT_CLIENT_SECRET,
        "refresh_token": YT_REFRESH_TOKEN,
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=tok_data, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        access_token = json.loads(r.read().decode())["access_token"]
    _ch_req = urllib.request.Request("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", headers={"Authorization": f"Bearer {access_token}"})
    with urllib.request.urlopen(_ch_req, timeout=20) as _cr:
        _ch_items = json.loads(_cr.read().decode()).get("items", [])
    _ch_id = _ch_items[0]["id"] if _ch_items else "NONE"
    _ch_title = _ch_items[0]["snippet"].get("title", "?") if _ch_items else "NONE"
    if _ch_id != "UCZcRKiIJDu33JlY2_sBYWDA":
        raise RuntimeError(f"WRONG CHANNEL: expected UCZcRKiIJDu33JlY2_sBYWDA, got {_ch_title} ({_ch_id})")

    meta = json.dumps({
        "snippet": {
            "title": title[:95],
            "description": (description.rstrip() + "\n\nDo you agree or disagree? Drop your take in the comments.\n\nOfficial Links: https://barmx.com/links\nDigital Store: https://barmx.com/store\n\n#gaming #gamingshorts #gamedesign #gamer #shorts")[:4900],
            "tags": ["gaming", "gamingshorts", "gamingfacts", "gamedesign", "fpsgaming", "esports", "gamer", "videogames", "pcgaming", "shorts"],
            "categoryId": "20",
        },
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
    }).encode("utf-8")

    init_req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=meta, method="POST",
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
        upload_url, data=video_bytes, method="PUT",
        headers={"Content-Type": "video/mp4", "Content-Length": str(len(video_bytes))},
    )
    with urllib.request.urlopen(up_req, timeout=180) as r:
        res = json.loads(r.read().decode())
    _vid = res.get("id", "")
    if _vid:
        try:
            from thumb_and_audio_utils import build_hq_thumbnail, upload_youtube_thumbnail
            _fr = str(video_path) + "_thumb_bg.jpg"
            _th = str(video_path) + "_thumb.jpg"
            subprocess.run(["ffmpeg", "-y", "-ss", "2", "-i", str(video_path), "-frames:v", "1", "-q:v", "2", _fr], capture_output=True)
            build_hq_thumbnail(_fr, title[:70], _th, is_arabic=False, accent="#22d3ee", badge="GAMING")
            _ok = upload_youtube_thumbnail(access_token, _vid, _th)
            print(f"THUMB_UPLOADED({_vid}): {_ok}")
        except Exception as _te:
            print(f"THUMB_WARN: {_te}")
    return f"https://youtube.com/shorts/{res['id']}"


def notify_and_log(title, topic, yt_url, lines=None, description=""):
    now_iso = datetime.datetime.utcnow().isoformat() + "Z"
    try:
        http_json(
            f"{SUPA_URL}/rest/v1/production_ledger",
            method="POST",
            headers={"apikey": SUPA_KEY, "Authorization": f"Bearer {SUPA_KEY}", "Prefer": "return=minimal"},
            data={
                "department": "الإنتاج",
                "agent_id": "media-viral-gaming",
                "project": "viral_gaming",
                "task_title": f"نشر شورتس Refaiy gaming: {title}",
                "research_notes": f"{topic[:90]} | {yt_url}",
                "metrics": {
                    "url": yt_url, "format": "viral_gaming_v3",
                    "title": title, "description": __import__("seo_packaging_agent", fromlist=["ensure_hashtags"]).ensure_hashtags(description, "gaming", is_short=True),
                },
                "cost_usd": 0,
                "revenue_usd": 0,
                "status": "published",
            },
        )
        http_json(
            f"{SUPA_URL}/rest/v1/agent_roster?id=eq.media-viral-gaming",
            method="PATCH",
            headers={"apikey": SUPA_KEY, "Authorization": f"Bearer {SUPA_KEY}", "Prefer": "return=minimal"},
            data={"last_run_at": now_iso, "last_summary": f"نشر شورتس Refaiy Gaming: {title[:60]}"},
        )
    except Exception as e:
        raise RuntimeError(f"Published gaming Short but failed to persist metadata: {e}") from e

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
                data={"chat_id": TG_CHAT, "text": msg[:4000]},
            )
        except Exception as e:
            print("Telegram warning:", e)


if __name__ == "__main__":
    published_list = fetch_published_history()
    topic, approved_row_id = select_fresh_topic(published_list)
    script = generate_script(topic, published_list)
    print("TITLE:", script["title"])
    mp4 = build_video(script)
    require_ai_images()
    _chk_png = str(mp4) + ".qa_frame.png"
    subprocess.run(["ffmpeg", "-y", "-ss", "2", "-i", str(mp4), "-frames:v", "1", _chk_png], capture_output=True)
    if os.path.exists(_chk_png):
        from PIL import Image as _Im, ImageStat as _St
        _st = _St.Stat(_Im.open(_chk_png).convert("RGB"))
        os.remove(_chk_png)
        if sum(_st.mean) / 3.0 < 16.0 or max(_st.stddev) < 10.0:
            raise RuntimeError(f"QA FAILED: black/blank frame detected (mean={sum(_st.mean)/3:.1f}, std={max(_st.stddev):.1f})")
    print("VIDEO_DUR:", get_duration(mp4))
    from qa_gate import enforce_qa_gate
    enforce_qa_gate(mp4, script["title"], "viral_gaming", min_dur=15.0, min_w=720, min_h=1280)
    url = upload_youtube(mp4, script["title"], script.get("description", ""))
    print("PUBLISHED:", url)
    notify_and_log(
        script["title"], topic, url, script.get("lines", []), script["description"]
    )
    if approved_row_id:
        mark_research_consumed(approved_row_id)
