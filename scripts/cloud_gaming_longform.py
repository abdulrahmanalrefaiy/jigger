#!/usr/bin/env python3
"""Refaiy Gaming — Long-Form YouTube Video Producer (every 2 days, 2560x1440, 30fps)."""
import asyncio, hashlib, io, json, os, random, re, subprocess, sys, time, urllib.parse, urllib.request
from pathlib import Path
from PIL import Image, ImageOps, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parent))

W, H, FPS = 2560, 1440, 30
WORK = Path("/tmp/gaming_longform")
WORK.mkdir(parents=True, exist_ok=True)
OUT_MP4 = WORK / "gaming_longform.mp4"
UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
_USED_HASHES = set()

TOPICS = [
    "How Modern Game AI Secretly Lies to Make You Feel Like a Genius",
    "The Hidden Physics Tricks That Made Classic Games Feel Unbelievable",
    "Why Boss Fights Break Your Brain: The Psychology of Perfect Difficulty",
    "How Procedural Worlds Avoid Feeling Empty — And Where They Fail",
    "The Invisible Sound Design Tricks Horror Games Use to Control Your Heartbeat",
    "Why NPCs Are Finally Starting to Remember What You Did",
    "How Hitstop, Screen Shake, and Coyote Time Secretly Save Bad Platformers",
    "The Real Math Behind Loot Drops, Near-Misses, and Player Addiction",
]

def _groq_json(messages, max_tokens=6000):
    """Groq JSON helper hardened for gpt-oss reasoning models.

    gpt-oss-120b/20b spend reasoning tokens inside max_tokens. With the old
    2200 cap the completion came back empty, which Groq reports as
    json_validate_failed with failed_generation:"" — so we raise the budget,
    ask for low reasoning effort, back off on TPM 429s, and reject empty
    completions before trying to parse them.
    """
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not set")
    url = "https://api.groq.com/openai/v1/chat/completions"
    attempts = [
        ("openai/gpt-oss-120b", True),
        ("openai/gpt-oss-120b", False),
        ("openai/gpt-oss-20b", True),
        ("llama-3.3-70b-versatile", True),
        ("llama-3.3-70b-versatile", False),
        ("llama-3.1-8b-instant", False),
        ("openai/gpt-oss-20b", False),
    ]
    last_err = None
    for model, use_json_mode in attempts:
        body = {
            "model": model,
            "messages": messages,
            "temperature": 0.72,
            "max_tokens": max_tokens,
            "reasoning_effort": "low",
        }
        if use_json_mode:
            body["response_format"] = {"type": "json_object"}
        for try_no in range(3):
            req = urllib.request.Request(
                url,
                data=json.dumps(body).encode("utf-8"),
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "User-Agent": "jigger-studio/1.0"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    content = json.loads(r.read().decode("utf-8"))["choices"][0]["message"].get("content") or ""
                if not content.strip():
                    raise RuntimeError("empty completion (reasoning consumed the token budget)")
                raw = content.strip()
                if raw.startswith("```"):
                    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.I).strip()
                m = re.search(r"\{.*\}", raw, re.S)
                return json.loads(m.group(0) if m else raw)
            except urllib.error.HTTPError as e:
                err_body = ""
                try:
                    err_body = e.read().decode("utf-8", errors="ignore")[:300]
                except Exception:
                    pass
                print(f"[groq_json] {model} json={use_json_mode} HTTP {e.code}: {err_body}")
                last_err = e
                if e.code == 429:
                    wait = 20 + 20 * try_no
                    m = re.search(r"try again in ([\d.]+)s", err_body)
                    if m:
                        wait = min(70.0, float(m.group(1)) + 2)
                    print(f"[groq_json] TPM 429 — waiting {wait:.0f}s before retry {try_no + 2}/3")
                    time.sleep(wait)
                    continue
                break
            except Exception as e:
                print(f"[groq_json] {model} json={use_json_mode} err: {e}")
                last_err = e
                break
    raise RuntimeError(f"Groq JSON failed across all fallbacks: {last_err}")

def write_episode(topic: str) -> dict:
    from growth_intel import safe_growth_prompt
    gi = safe_growth_prompt("gaming")
    sys_msg = (
        "You are the lead writer and director for Refaiy Gaming (deep, entertaining English gaming essays & hidden mechanics). "
        "Tone: sharp, human, curious, cinematic—never robotic or generic. "
        "Avoid clichés like 'In today's video', 'Let's dive in', 'Without further ado'. Return JSON ONLY."
    )
    user_msg = f"""{gi}
Write a cohesive 5-to-7 minute deep-dive YouTube video script (~750-950 spoken words) on:
"{topic}"

Return JSON with this exact schema:
{{
  "title": "High-CTR YouTube title under 80 chars",
  "description": "Engaging 2-3 sentence description + 5 gaming hashtags",
  "chapters": [
    {{
      "heading": "Short chapter title",
      "speaker": "A or B",
      "text": "110-140 spoken words with natural pacing, pauses (...), curiosity, and emotional contrast (tension, surprise, payoff).",
      "visual_prompt": "Detailed cinematic 16:9 widescreen gaming art prompt, dramatic lighting, centered subject, consistent dark neon aesthetic, no text"
    }}
  ]
}}
Rules:
- Exactly 6 chapters: 1) Cold-open Hook, 2) The Player Myth, 3) How the Mechanic Really Works, 4) Real-World Game Breakdown, 5) The Emotional Twist, 6) Takeaway & Debate Question.
- Alternate speaker naturally between A (host/skeptic) and B (game-tech insider).
- Every visual_prompt MUST describe a unique scene matching that exact chapter and end with 'no text'.
- Focus the episode on compelling gaming topics (new/upcoming releases, game design breakdowns, Minecraft/Fortnite mechanics, or reaction-time science) with tight pacing and high viewer retention.
- Naturally weave ONE smooth, engaging promo moment (never pushy or spammy) spotlighting our free browser & Telegram neon reflex games: RideLoop 3D and Zunorik 3D, inviting viewers to test their reflexes via the direct links in the description.
"""
    data = _groq_json([{"role": "system", "content": sys_msg}, {"role": "user", "content": user_msg}])
    if not data.get("chapters") or len(data["chapters"]) < 4:
        raise RuntimeError("Invalid episode JSON from Groq")
    return data

def fetch_scene_image(prompt: str, out_png: Path):
    full_prompt = f"{prompt}, cinematic 16:9 widescreen gaming illustration, sharp focus, rich contrast, no text"
    for attempt in range(4):
        try:
            seed = random.randint(1000, 999999)
            q = urllib.parse.quote(full_prompt[:450])
            try:
                from pixabay_photo import fetch_pixabay_photo
                if False:  # disabled off-topic Pixabay stock hijack
                    return True
            except Exception as _pe:
                print(f'[pixabay_photo] skip: {_pe}')
            url = f"https://image.pollinations.ai/prompt/{q}?width=1280&height=720&nologo=true&seed={seed}"
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=90) as r:
                raw = r.read()
            h = hashlib.sha256(raw).hexdigest()
            if h in _USED_HASHES:
                raise RuntimeError("duplicate hash")
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            im = ImageOps.fit(im, (W, H), method=Image.Resampling.LANCZOS)
            if max(ImageStat.Stat(im).stddev) < 10.0:
                raise RuntimeError("blank image")
            _USED_HASHES.add(h)
            im.save(out_png, format="PNG")
            print(f"[img] OK seed={seed} -> {out_png.name}")
            return True
        except Exception as e:
            print(f"[img] attempt {attempt+1}/4 failed: {e}")
            time.sleep(1.5)
    raise RuntimeError(f"Failed to fetch unique scene image for {out_png.name}")

def synth_chapter_audio(text: str, speaker: str, out_mp3: Path):
    from emotion_director import get_kokoro_speed, get_edge_prosody
    from kokoro_tts import try_kokoro_voice
    kv = "am_adam" if speaker == "A" else "af_heart"
    emo, speed = get_kokoro_speed(text, base_speed=1.03)
    print(f"[audio] speaker={speaker} emo={emo} kokoro={kv} speed={speed}")
    if try_kokoro_voice(text, out_mp3, voice=kv, speed=speed):
        return
    import edge_tts
    from thumb_and_audio_utils import sanitize_tts_text
    ev = "en-US-AndrewNeural" if speaker == "A" else "en-US-AvaNeural"
    rate, pitch = "+1%", "+0Hz"
    async def _run():
        await edge_tts.Communicate(sanitize_tts_text(text, is_arabic=False), voice=ev, rate=rate, pitch=pitch).save(str(out_mp3))
    asyncio.run(_run())
    if not out_mp3.exists() or out_mp3.stat().st_size < 1000:
        raise RuntimeError("TTS failed for both Kokoro and edge-tts")

def probe_dur(path: Path) -> float:
    return float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        text=True,
    ).strip())

def render_segment(img_png: Path, audio_mp3: Path, out_seg: Path, idx: int):
    """2.5K 2560x1440 cinematic Ken Burns + color grade + auto-ducking ambient bed."""
    try:
        from audio_bed_agent import mix_voice_with_ambient_bed
        from cinematic_render_agent import render_cinematic_scene
        mixed = Path(str(audio_mp3) + ".mixed.wav")
        mix_voice_with_ambient_bed(Path(audio_mp3), mixed, channel="gaming", bed_gain=0.20)
        render_cinematic_scene(Path(img_png), mixed, Path(out_seg), channel="gaming", scene_idx=idx, portrait=False, crf=15, preset="medium")
        return
    except Exception as _ce:
        print(f"[gaming_longform] cinematic fallback on seg {idx}: {_ce}")
    dur = probe_dur(audio_mp3)
    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},eq=contrast=1.08:saturation=1.18,unsharp=5:5:0.65:5:5:0.0,format=yuv420p"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-i", str(img_png), "-i", str(audio_mp3),
        "-vf", vf, "-af", "highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000",
        "-t", f"{dur:.3f}", "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "15",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(out_seg),
    ], check=True)

def upload_to_gaming_youtube(mp4: Path, title: str, description: str) -> str:
    cid = os.environ.get("YOUTUBE_CLIENT_ID", "")
    sec = os.environ.get("YOUTUBE_CLIENT_SECRET", "")
    rtok = os.environ.get("YOUTUBE_VIRAL_REFRESH_TOKEN", "")
    if not cid or not sec or not rtok:
        raise RuntimeError("Missing YouTube OAuth secrets for Refaiy Gaming")
    tok_data = urllib.parse.urlencode({
        "client_id": cid, "client_secret": sec, "refresh_token": rtok, "grant_type": "refresh_token"
    }).encode("utf-8")
    with urllib.request.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data=tok_data, method="POST"), timeout=25) as r:
        at = json.loads(r.read().decode("utf-8"))["access_token"]
    meta = json.dumps({
        "snippet": {"title": title[:95], "description": __import__("seo_packaging_agent", fromlist=["ensure_hashtags"]).ensure_hashtags(description[:4800], "gaming", is_short=False), "categoryId": "20", "defaultLanguage": "en"},
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
    }).encode("utf-8")
    init = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=meta,
        headers={
            "Authorization": f"Bearer {at}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
            "X-Upload-Content-Length": str(mp4.stat().st_size),
        },
        method="POST",
    )
    with urllib.request.urlopen(init, timeout=30) as r:
        up_url = r.headers["Location"]
    with urllib.request.urlopen(urllib.request.Request(up_url, data=mp4.read_bytes(), headers={"Authorization": f"Bearer {at}", "Content-Type": "video/mp4"}, method="PUT"), timeout=300) as r:
        vid = json.loads(r.read().decode("utf-8"))["id"]
    try:
        from yt_comment_helper import post_first_comment
        _tok = locals().get('at') or locals().get('access_token') or locals().get('token') or ''
        post_first_comment(_tok, vid, 'zynx')
    except Exception as _ce:
        print('[yt_comment] err:', _ce)
    return f"https://youtube.com/watch?v={vid}"

def main():
    try:
        from studio_config import is_channel_enabled
        if not is_channel_enabled('gaming', True):
            print('[gaming_longform] disabled in data/studio_config.json')
            return
    except Exception:
        pass
    day_idx = int(time.strftime("%j")) % len(TOPICS)
    topic = os.environ.get("GAMING_TOPIC", "").strip() or TOPICS[day_idx]
    print(f"[gaming_longform] Topic: {topic}")
    ep = write_episode(topic)
    try:
        from script_critic_agent import critique_script
        _full_txt = " ".join(c.get("text", "") for c in ep.get("chapters", []))
        print("[gaming_longform] critic:", critique_script(_full_txt, "gaming"))
    except Exception as _sc:
        print("[gaming_longform] critic warn:", _sc)
    segs, chapter_ts, cursor = [], [], 0.0
    if ep.get("chapters") and "subscribe" not in (ep["chapters"][-1].get("text") or "").lower():
        ep["chapters"][-1]["text"] = (ep["chapters"][-1].get("text") or "").rstrip() + " If you want more deep-dive gaming breakdowns like this, hit subscribe and turn on the notification bell so you never miss the next episode."
    for i, ch in enumerate(ep["chapters"]):
        img_p, aud_p, seg_p = WORK / f"ch_{i}.png", WORK / f"ch_{i}.mp3", WORK / f"ch_{i}.mp4"
        fetch_scene_image(ch["visual_prompt"], img_p)
        synth_chapter_audio(ch["text"], ch.get("speaker", "A"), aud_p)
        render_segment(img_p, aud_p, seg_p, i)
        mm, ss = divmod(int(cursor), 60)
        chapter_ts.append(f"{mm:02d}:{ss:02d} {ch.get('heading', f'Part {i+1}')}")
        cursor += probe_dur(seg_p)
        segs.append(seg_p)

    ct = WORK / "concat.txt"
    ct.write_text("\n".join(f"file '{p}'" for p in segs), encoding="utf-8")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(ct),
        "-c", "copy", "-movflags", "+faststart", str(OUT_MP4),
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    desc = (
        ep.get("description", "").rstrip()
        + "\n\nPlay RideLoop 3D: https://barmx.pages.dev/tideloop/"
        + "\nPlay Zunorik 3D: https://barmx.pages.dev/zunorik/"
        + "\nTelegram: https://barmx.pages.dev/tideloop-tg/ | https://barmx.pages.dev/zunorik-tg/"
        + "\n\nChapters:\n" + "\n".join(chapter_ts)
    )
    from qa_gate import enforce_qa_gate
    enforce_qa_gate(OUT_MP4, ep["title"], "gaming_longform", min_dur=60.0, min_w=1280, min_h=720)
    yt_url = upload_to_gaming_youtube(OUT_MP4, ep["title"], desc)
    try:
        from thumbnail_agent import build_fullhd_thumbnail
        vid_id = yt_url.split("v=")[-1].split("&")[0]
        thumb_jpg = WORK / "gaming_thumb.jpg"
        import random as _tr; _cands = sorted(WORK.glob("ch_*.png")); _pick_th = _tr.choice(_cands) if _cands else (WORK / "ch_0.png"); _short_gt = " ".join(ep["title"].split("|")[0].split("—")[0].split()[:4]); build_fullhd_thumbnail(_pick_th, _short_gt, thumb_jpg, size=(1280, 720), accent_rgb=(34, 211, 238))
        tok_data = urllib.parse.urlencode({
            "client_id": os.environ["YOUTUBE_CLIENT_ID"],
            "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
            "refresh_token": os.environ["YOUTUBE_VIRAL_REFRESH_TOKEN"],
            "grant_type": "refresh_token",
        }).encode()
        with urllib.request.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data=tok_data, method="POST"), timeout=30) as tr:
            at_tok = json.loads(tr.read().decode("utf-8"))["access_token"]
        subprocess.run([
            "curl", "-sS", "-X", "POST", f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid_id}",
            "-H", f"Authorization: Bearer {at_tok}", "-H", "Content-Type: image/jpeg", "--data-binary", f"@{thumb_jpg}",
        ], check=False)
    except Exception as _te:
        print("Thumbnail warning:", _te)
    print(f"PUBLISHED [gaming_longform]: {yt_url}")

if __name__ == "__main__":
    main()
