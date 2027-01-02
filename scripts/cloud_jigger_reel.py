#!/usr/bin/env python3
"""
BarMX / JIGGER V3 — High-Res Bar & Hospitality Reels (1080x1920, 30 FPS)
- Strict deduplication against Supabase production_ledger (project=jigger)
- Unique per-beat bar-cinema visuals (Flux + LANCZOS) blended with real Playwright app.html & live-demo screens
- Dynamic Ken Burns pan/zoom, glassmorphic stat overlays, realistic bar ambience + SFX whoosh cues
- Natural peer bar-manager voiceover with reactions & sharp hooks
"""
import asyncio, base64, datetime, io, time, json, math, os, random, re, struct, subprocess, urllib.error, urllib.parse, urllib.request, wave
from pathlib import Path
try:
    from asset_pool import fetch_pexels_or_library, save_to_library
except Exception:
    fetch_pexels_or_library = None
    save_to_library = None
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageStat
from media_metadata import DuplicateMetadataError, finalize_metadata, history_entry, prompt_guidance

W, H, FPS = 1080, 1920, 30
AI_W, AI_H = 576, 1024
ai_images_ok = 0
fallback_count = 0
total_scenes = 0
WORK = Path("/tmp/jigger_cloud_reel")
WORK.mkdir(parents=True, exist_ok=True)
OUT_MP4 = WORK / "jigger_short.mp4"
SB_URL = "https://gwhwevsjfrqewvoeaquz.supabase.co"


def require_ai_images():
    if total_scenes == 0:
        raise RuntimeError("No scenes generated")
    if fallback_count or ai_images_ok < total_scenes:
        raise RuntimeError(f"ABORT UPLOAD: visual QA failed (ai_images_ok={ai_images_ok}/{total_scenes}, fallback_count={fallback_count})")


TOPICS = [
    "3 numbers every bar manager checks before locking up at 2 AM (speed-rail variance, top-5 par levels, 30-sec bottle log)",
    "Why a 15ml free-pour drift costs $142 a weekend across 80 cocktails — real bar math",
    "How to stop iced coffee and cocktail recipes from tasting different on every shift",
    "Why Sunday night Excel inventory sheets are always wrong — and the 2-minute shift fix",
    "The hidden $380/month leak hiding in your house gin & tequila well bottles",
    "How a 60-second pre-shift par check stops Friday night 86s before doors open",
    "Why bartender jigger speed beats free-pouring on both ticket time and pour cost %",
    "How specialty coffee bars cut milk & syrup waste by 18% with standardized recipe cards",
    "The real reason your bar's theoretical pour cost is 19% while actual sits at 26%",
    "How to train a brand-new barback on bottle specs in under 10 minutes",
]


def normalize_words(txt: str) -> set:
    cleaned = re.sub(r"[^\w\s]", " ", txt.lower())
    return {w for w in cleaned.split() if len(w) > 2}


def is_similar(candidate: str, published_list: list) -> bool:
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


def fetch_published_history() -> list:
    svc = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not svc:
        raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY is required to enforce media metadata uniqueness")
    try:
        url = f"{SB_URL}/rest/v1/production_ledger?project=eq.jigger&status=eq.published&select=task_title,research_notes,metrics&order=id.desc&limit=1000"
        r = subprocess.run(
            ["curl", "-fsS", url, "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}"],
            capture_output=True, text=True, check=True,
        )
        rows = json.loads(r.stdout)
        if isinstance(rows, list):
            return [history_entry(row) for row in rows]
        raise RuntimeError("Supabase published-history response was not a list")
    except Exception as e:
        raise RuntimeError(f"Unable to load published metadata history: {e}") from e


def mark_research_consumed(row_id: int):
    svc = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not (svc and row_id):
        return
    try:
        subprocess.run([
            "curl", "-sS", "-X", "PATCH",
            f"{SB_URL}/rest/v1/production_ledger?id=eq.{row_id}",
            "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}",
            "-H", "Content-Type: application/json", "-H", "Prefer: return=minimal",
            "-d", json.dumps({"status": "consumed"}),
        ], check=False)
    except Exception:
        pass


def select_fresh_topic(published_list: list):
    svc = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if svc:
        try:
            url = f"{SB_URL}/rest/v1/production_ledger?department=eq.%D8%A7%D9%84%D8%A3%D8%A8%D8%AD%D8%A7%D8%AB&project=eq.jigger&status=eq.approved&order=id.desc&limit=10"
            r = subprocess.run(
                ["curl", "-sS", url, "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}"],
                capture_output=True, text=True, check=True,
            )
            rows = json.loads(r.stdout)
            if isinstance(rows, list):
                for row in rows:
                    notes = (row.get("research_notes") or "").strip()
                    if notes and not is_similar(notes, published_list):
                        print(f"Using fresh approved JIGGER research #{row.get('id')}: {notes[:80]}")
                        return notes, row.get("id")
        except Exception as e:
            print("fetch_approved_topic fallback:", e)

    fresh = [t for t in TOPICS if not is_similar(t, published_list)]
    pool = fresh if fresh else TOPICS
    chosen = random.choice(pool)
    print(f"Selected fresh JIGGER topic: {chosen[:80]}")
    return chosen, None


def log_production(title: str, description: str, topic: str, yt_url: str, qa_summary: str):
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
            "research_notes": f"{topic[:90]} | {yt_url} | {qa_summary}",
            "metrics": {
                "url": yt_url, "qa": qa_summary, "format": "bar_reel_v3",
                "title": title, "description": description,
            },
            "cost_usd": 0,
            "revenue_usd": 0,
            "status": "published",
        }]
        subprocess.run(
            ["curl", "-fsS", "-X", "POST", f"{SB_URL}/rest/v1/production_ledger",
             "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}",
             "-H", "Content-Type: application/json", "-H", "Prefer: return=minimal",
             "-d", json.dumps(entry, ensure_ascii=False)],
            check=True,
        )
        subprocess.run(
            ["curl", "-fsS", "-X", "PATCH", f"{SB_URL}/rest/v1/agent_roster?id=eq.media-jigger-reels",
             "-H", f"apikey: {svc}", "-H", f"Authorization: Bearer {svc}",
             "-H", "Content-Type: application/json", "-H", "Prefer: return=minimal",
             "-d", json.dumps({"last_run_at": now_iso, "last_summary": f"نشر شورتس جيكر ({qa_summary})"}, ensure_ascii=False)],
            check=True,
        )
    except Exception as e:
        raise RuntimeError(f"Published JIGGER reel but failed to persist metadata: {e}") from e



def robust_groq_json(messages, temperature=0.60):
    key = os.environ["GROQ_API_KEY"]
    models = ("openai/gpt-oss-120b", "openai/gpt-oss-20b")
    last_err = None
    for model in models:
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "BarMX-Jigger/1.0 (+https://barmx.com)"},
            method="POST",
        )
        for attempt in range(2):
            try:
                with urllib.request.urlopen(req, timeout=45) as response:
                    raw = json.loads(response.read().decode("utf-8"))
                if "choices" not in raw:
                    last_err = raw.get("error", raw)
                    print(f"Groq {model} non-choice:", str(last_err)[:180])
                    break
                content = (raw["choices"][0]["message"]["content"] or "").strip()
                content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.IGNORECASE | re.DOTALL).strip()
                try:
                    return json.loads(content)
                except json.JSONDecodeError:
                    match = re.search(r"\{.*\}", content, re.DOTALL)
                    if match:
                        return json.loads(match.group(0))
                    raise
            except urllib.error.HTTPError as error:
                body = error.read().decode("utf-8", errors="replace")
                last_err = f"HTTP {error.code}: {body[:300]}"
                print(f"Groq {model} HTTP error:", last_err)
                if error.code == 404 or attempt == 1:
                    break
                if error.code == 429:
                    time.sleep(2.0)
            except Exception as error:
                last_err = error
                print(f"Groq {model} attempt {attempt + 1} error:", error)
                if attempt == 1:
                    break
                time.sleep(2.0)
    raise RuntimeError(f"All Groq models failed: {last_err}")


def groq_story(topic: str, published_list: list, attempt: int = 0):
    key = os.environ["GROQ_API_KEY"]
    recent = " | ".join(p.split("|")[0][:55] for p in published_list[:10])
    payload_base = {
        "messages": [
            {"role": "system", "content": "Return strict JSON only. Sound like a real veteran bar manager talking naturally to peers with genuine reactions and zero AI fluff. Spoken beats must contain only natural words actually said aloud, never stage directions, speaker labels, or meta narration."},
            {"role": "user", "content": f"""{__import__("growth_intel").safe_growth_prompt("barmx")}Write a sharp, agency-grade 28-second English B2B commercial YouTube Short script on: "{topic}".
Position BarMX (barmx.com) as the flagship hospitality profit platform and mention zero fabricated client counts or fake testimonials — use transparent real bar math only.
DO NOT repeat these previously published titles: [{recent}]

Rules:
- 4 high-retention story beats: (1) Scroll-stopping 2s Hook with a real bar/restaurant loss number (pouring waste, blind shift counts, WhatsApp team chaos, or wrong pour cost), (2) Sharp Pain/Reaction, (3) Real Math + JIGGER by BarMX fix (inventory, recipe cost, Team Hub RBAC/chat, or supplier order), (4) Crisp CTA to barmx.com.
- Natural spoken English with contractions ("you're", "don't", "here's") and authentic bar-floor reactions ("Think 15ml doesn't matter? Watch what happens on a Friday rush...").
- Provide 4 distinct vertical 9:16 moody craft-bar visual prompts (one for each beat, cinematic photography, amber lighting, no text).
- Direct each frame as a cinematic progression: wide establishing bar shot; intimate medium over-the-shoulder app/workflow shot; dramatic close-up of a measured pour with rim light; poetic wide closing shot. Use macro cocktail photography, dark-slate studio lighting, moody luxury, no text or watermark.
- The final beat must include this exact CTA: "Try 2 Free AI Pour-Cost Menu Audits — cut bar waste in 10 seconds."
- Mention barmx.com/audit naturally only in the final CTA beat.
- Write hooks for real bartenders, bar managers, cafe owners, and restaurant owners who comment and save practical profit tips.
- Return a fresh B2B description with a concrete takeaway, 1 short comment question, and clean links: barmx.com/audit (Free AI Menu Audit), barmx.com/shop (Full $29 Audit & Pro), barmx.com/ringfoods (24/7 AI Restaurant Orders Partner), and barmx.com/links. {prompt_guidance("jigger")}
Return JSON:
{{
  "title": "Short punchy YouTube title under 80 chars + #Shorts",
  "description": "A unique description for this exact video",
  "headline": "BIG 4-6 WORD ON-SCREEN HEADLINE",
  "stat_big": "-$142 / wk",
  "stat_label": "15ml rush over-pour drift",
  "scene_prompts": ["...", "...", "...", "..."],
  "beats": ["...", "...", "...", "..."]
}}"""}
        ],
        "temperature": 0.60,
        "response_format": {"type": "json_object"},
    }
    res = robust_groq_json(payload_base["messages"], temperature=0.60)
    if len(res.get("beats", [])) >= 4:
        try:
            res["title"], res["description"] = finalize_metadata(
                "jigger", res.get("title"), res.get("description"), topic, published_list
            )
            audit_cta = "Try 2 Free AI Pour-Cost Menu Audits — cut bar waste in 10 seconds"
            res["description"] = (
                f"{res['description'].rstrip()}\n\n"
                "What's the #1 drink-waste or pour-cost leak at your bar? Drop it in the comments.\n\n"
                f"{audit_cta}:\n"
                "Free AI Menu Audit: https://barmx.com/audit\n"
                "Official Website: https://barmx.com\n"
                "JIGGER Web App: https://barmx.com/app\n"
                "Pricing ($29/mo | $290/yr): https://barmx.com/pricing\nPartner Program (15% Recurring): https://barmx.com/partner\n"
                "AI Phone Ordering Partner: https://barmx.com/ringfoods\n"
                "All Official Links: https://barmx.com/links\n\n"
                "#barmanagement #bartender #barowner #pourcost #hospitality #barmx #shorts"
            )
            if audit_cta.lower() not in res["beats"][-1].lower():
                res["beats"][-1] = f"{res['beats'][-1].rstrip()} {audit_cta}."
            return res
        except DuplicateMetadataError as error:
            if attempt >= 2:
                raise
            print("Regenerating duplicate JIGGER metadata:", error)
            history = list(published_list)
            history.insert(0, f"TITLE: {error.title}\nDESCRIPTION: {error.description}")
            return groq_story(topic, history, attempt + 1)
    raise RuntimeError("Groq returned incomplete JIGGER beats")


def make_bar_groove_and_ambience(path: Path, dur: float):
    """Moody upscale bar lounge beat: warm Rhodes chords, deep kick, crisp hi-hat & bassline."""
    sr = 44100
    chords = [
        [220.00, 261.63, 329.63, 392.00],  # Am7
        [174.61, 220.00, 261.63, 329.63],  # Fmaj7
        [146.83, 220.00, 261.63, 349.23],  # Dm7
        [164.81, 246.94, 293.66, 392.00],  # Em7
    ]
    roots = [55.00, 43.65, 36.71, 41.20]
    beat = 0.60  # 100 BPM lounge groove
    lp = 0.0
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(int(sr * dur)):
            t = i / sr
            bar_idx = int(t / (beat * 4)) % 4
            chord = chords[bar_idx]
            root = roots[bar_idx]
            lt = t % (beat * 4)
            pad_env = math.sin(min(1.0, lt / 0.30) * math.pi / 2) * math.exp(-lt * 0.32)
            pad = sum((math.sin(2 * math.pi * f * t) + 0.25 * math.sin(2 * math.pi * f * 2 * t)) * 0.11 for f in chord) * pad_env
            bt = t % beat
            bass = math.sin(2 * math.pi * root * t) * (0.28 + 0.18 * math.exp(-bt * 6))
            kfreq = 48 + 90 * math.exp(-bt * 28)
            kick = math.sin(2 * math.pi * kfreq * bt) * math.exp(-bt * 13) * 0.42
            ht = (t + beat * 0.5) % beat
            noise = random.random() * 2 - 1
            lp = lp * 0.72 + noise * 0.28
            hat = (noise - lp) * math.exp(-ht * 38) * 0.12
            room = lp * 0.02
            s = max(-0.95, min(0.95, (pad + bass + kick + hat + room) * 0.72))
            frames += struct.pack("<h", int(s * 32767))
        wf.writeframes(frames)


def make_whoosh_sfx(path: Path, dur: float = 0.48):
    """Crisp cinematic transition whoosh + soft sub-bass impact hit."""
    sr = 44100
    lp = 0.0
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(int(sr * dur)):
            t = i / sr
            p = t / dur
            alpha = 0.06 + 0.36 * math.sin(math.pi * p)
            lp = lp * (1.0 - alpha) + (random.random() * 2 - 1) * alpha
            env = math.sin(math.pi * p) ** 1.4
            hit = math.sin(2 * math.pi * (85 - 45 * p) * t) * math.exp(-t * 14) * 0.38
            s = max(-0.95, min(0.95, (lp * 0.85 * env) + hit))
            frames += struct.pack("<h", int(s * 32767))
        wf.writeframes(frames)


def audio_crossfade_graph(segment_count: int):
    filters = []
    current = "1:a"
    for input_idx in range(2, segment_count + 1):
        output = f"xf{input_idx}"
        filters.append(f"[{current}][{input_idx}:a]acrossfade=d=0.25:c1=tri:c2=tri[{output}]")
        current = output
    filters.append(f"[{current}]loudnorm=I=-16:TP=-1.5:LRA=11[master]")
    return ";".join(filters)


def try_huggingface_flux_fallback(prompt: str, out_png: Path) -> bool:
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
            image = __import__("PIL.ImageOps", fromlist=["ImageOps"]).fit(Image.open(io.BytesIO(image_bytes)).convert("RGB"), (W, H), method=Image.Resampling.LANCZOS)
            if max(ImageStat.Stat(image).stddev) <= 8.0:
                raise RuntimeError("generated image is nearly blank")
            image.save(out_png, format="PNG")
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
                if False:  # disabled off-topic Pixabay stock hijack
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
            image = __import__("PIL.ImageOps", fromlist=["ImageOps"]).fit(Image.open(io.BytesIO(image_bytes)).convert("RGB"), (W, H), method=Image.Resampling.LANCZOS)
            if max(ImageStat.Stat(image).stddev) <= 10.0:
                raise RuntimeError("generated image is nearly blank")
            _dedup.add(h)
            image.save(out_png, format="PNG")
            print(f"Using unique HD Pollinations AI image (seed={seed})")
            return True
        except Exception as error:
            print(f"Pollinations AI attempt {attempt + 1}/2 failed: {type(error).__name__}: {error}")
    return False


def fetch_bar_scene(prompt: str, out_png: Path, idx: int):
    global ai_images_ok, fallback_count, total_scenes
    total_scenes += 1
    shot_direction = (
        "atmospheric wide establishing shot of the luxury cocktail bar",
        "intimate medium over-the-shoulder shot of bartender and live inventory app",
        "dramatic emotional macro close-up of a precise jigger pour with rim lighting",
        "poetic wide closing shot at warm sunset or deep night",
    )[idx % 4]
    full = (
        f"{shot_direction}, {prompt}, moody luxury cocktail-bar macro photography, "
        "dark-slate studio lighting, warm amber practicals, crisp American hospitality commercial, "
        "vertical 9:16, photorealistic cinema frame, no text, no watermark"
    )
    account_id = os.environ.get("CF_ACCOUNT_ID", "").strip() or "09a4324bba731015c6b0a634a8af754c"
    api_token = os.environ.get("CF_API_TOKEN", "").strip()
    last_error = "CF_API_TOKEN is missing" if not api_token else "Cloudflare Workers AI returned no usable image"
    if api_token:
        url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
        payload = json.dumps({"prompt": full, "steps": 4}).encode("utf-8")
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
                image = Image.open(io.BytesIO(image_bytes))
                image.verify()
                image = ImageOps.fit(
                    Image.open(io.BytesIO(image_bytes)).convert("RGB"),
                    (W, H),
                    method=Image.Resampling.LANCZOS,
                )
                if max(ImageStat.Stat(image).stddev) > 8.0:
                    image.save(out_png, format="PNG")
                    ai_images_ok += 1
                    return
                last_error = "Workers AI image was nearly blank (HTTP 200)"
                print('Cloudflare Workers AI HTTP 200 error JSON: {"error":"image is blank or nearly blank"}')
            except urllib.error.HTTPError as error:
                error_body = error.read().decode("utf-8", errors="replace")
                try:
                    error_json = json.loads(error_body)
                except json.JSONDecodeError:
                    error_json = error_body
                print(f"Cloudflare Workers AI HTTP {error.code} error JSON: {json.dumps(error_json, ensure_ascii=False)}")
                last_error = f"HTTP {error.code}: {error_body}"
            except Exception as error:
                last_error = f"{type(error).__name__}: {error}"
                try:
                    error_json = json.loads(body.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    error_json = {"error": last_error}
                print(f"Cloudflare Workers AI HTTP {http_status or 'unavailable'} error JSON: {json.dumps(error_json, ensure_ascii=False)}")
            print(f"Cloudflare Workers AI attempt {attempt + 1}/2 failed for scene {idx}: {last_error}")
    if try_huggingface_flux_fallback(full, out_png):
        if save_to_library:
            save_to_library("barmx", out_png)
        ai_images_ok += 1
        return
    if fetch_pexels_or_library and fetch_pexels_or_library("barmx", out_png, (W, H)):
        fallback_count += 1
        return
    fallback_count += 1
    print(f"Using BarMX cinematic fallback after Workers AI failure: {last_error}")
    bg = Image.new("RGB", (W, H), (14, 10, 8))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((180, 320, 900, 1040), fill=(245, 158, 11, 55))
    Image.alpha_composite(bg.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(90))).convert("RGB").save(out_png)


def _looks_blank(path: Path) -> bool:
    """True when a captured frame is near-black or has no contrast."""
    try:
        from PIL import Image, ImageStat
        st = ImageStat.Stat(Image.open(path).convert("RGB"))
        return (sum(st.mean) / 3.0) < 16.0 or max(st.stddev) < 10.0
    except Exception:
        return False


async def capture_app_screens():
    # barmx.com/app.html keeps polling, so wait_until="networkidle" never
    # settles and times out at 25s. The dead capture then poisoned the reel
    # with a near-black frame and verify_media_qa rejected the whole render
    # (mean=15.0). Wait for DOM instead, let the page paint, retry once, and
    # drop any capture that is still blank so the scene falls back cleanly.
    from playwright.async_api import async_playwright

    targets = [
        ("https://barmx.com/app.html", WORK / "app_screen.png", 1800),
        ("https://barmx.com/#live-demo", WORK / "demo_screen.png", 1500),
    ]

    try:
        async with async_playwright() as p:
            b = await p.chromium.launch()
            page = await b.new_page(viewport={"width": 430, "height": 932}, device_scale_factor=2)
            for url, out, settle in targets:
                for attempt in (1, 2):
                    try:
                        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                        await page.wait_for_timeout(settle)
                        await page.screenshot(path=str(out))
                        if _looks_blank(out):
                            raise RuntimeError("captured frame is near-black")
                        print(f"Captured {url} -> {out.name} (attempt {attempt})")
                        break
                    except Exception as e:
                        print(f"Playwright capture failed for {url} (attempt {attempt}): {e}")
                        if attempt == 2 and out.exists():
                            out.unlink(missing_ok=True)
            await b.close()
    except Exception as e:
        print("Playwright fallback:", e)


async def build_tts(beats):
    import edge_tts
    cues, files, cur_t = [], [], 0.0
    for idx, txt in enumerate(beats):
        mp3 = WORK / f"b_{idx}.mp3"
        _used = None
        try:
            from studio_engine import try_studio_voice
            _used = try_studio_voice(txt, mp3, "barmx")
        except Exception: pass
        if not _used:
            try:
                from kokoro_tts import try_kokoro_voice
                from emotion_director import get_kokoro_speed
                _emo, _ks = get_kokoro_speed(txt, base_speed=1.02)
                print(f"[emo] jigger={_emo} speed={_ks}")
                if try_kokoro_voice(txt, mp3, voice="am_michael", speed=_ks):
                    _used = f"kokoro:am_michael:{_emo}"
            except Exception: pass
        if not _used:
            _voices = ["en-US-AndrewNeural"]  # locked single narrator
            _last_err = None
            _ok = False
            for _v in _voices:
                for _att in range(2):
                    try:
                        if mp3.exists():
                            mp3.unlink()
                        from thumb_and_audio_utils import sanitize_tts_text
                        from emotion_director import get_edge_prosody
                        _emo, _er, _ep = "steady_bar", "+0%", "-1Hz"
                        comm = edge_tts.Communicate(sanitize_tts_text(txt, is_arabic=False), voice=_v, rate=_er, pitch=_ep)
                        await comm.save(str(mp3))
                        if mp3.exists() and mp3.stat().st_size > 1000:
                            _ok = True
                            break
                    except Exception as _e:
                        _last_err = _e
                        print(f"[edge-tts retry] {_v} attempt {_att+1}: {_e}")
                    await asyncio.sleep(2 * (_att + 1))
                if _ok:
                    break
            if not _ok:
                try:
                    import urllib.parse, urllib.request
                    _q = urllib.parse.urlencode({"ie": "UTF-8", "q": txt[:180], "tl": "en", "client": "tw-ob"})
                    _greq = urllib.request.Request(f"https://translate.google.com/translate_tts?{_q}", headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(_greq, timeout=20) as _gr:
                        mp3.write_bytes(_gr.read())
                    if mp3.exists() and mp3.stat().st_size > 1000:
                        print("[TTS fallback] Google Translate TTS OK")
                        _ok = True
                except Exception as _ge:
                    print(f"[TTS fallback] gTTS failed: {_ge}")
            if not _ok:
                raise RuntimeError(f"edge-tts failed after retries: {_last_err}")
        dur = float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)],
            capture_output=True, text=True, check=True,
        ).stdout.strip())
        cues.append((cur_t, cur_t + dur, txt))
        cur_t += dur
        files.append(mp3)
    return files, cues, cur_t


def make_beat_overlay(story, beat_idx: int, beat_text: str, app_img, demo_img, out_png: Path):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.rectangle((0, 0, W, 320), fill=(10, 8, 6, 175))
    for y in range(H - 650, H):
        alpha = int(195 * (y - (H - 650)) / 650)
        d.line((0, y, W, y), fill=(10, 8, 6, alpha), width=1)

    f_bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    f_mono = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
    fb = ImageFont.truetype(f_bold, 50)
    fm = ImageFont.truetype(f_mono, 26)
    fbig = ImageFont.truetype(f_bold, 102)
    fstat = ImageFont.truetype(f_bold, 34)

    d.text((72, 68), "BARMX · JIGGER", font=fm, fill=(245, 158, 11, 255))
    d.text((72, 138), story.get("headline", "BAR POUR-COST MATH")[:28], font=fb, fill=(248, 250, 252, 255))

    if beat_idx in (0, 1):
        d.rounded_rectangle((72, 340, W - 72, 640), radius=28, fill=(28, 14, 14, 215), outline=(239, 68, 68, 255), width=3)
        d.text((112, 375), story.get("stat_big", "-$142 / wk"), font=fbig, fill=(239, 68, 68, 255))
        d.text((112, 520), story.get("stat_label", "15ml rush over-pour drift"), font=fstat, fill=(248, 250, 252, 255))
        if demo_img and beat_idx == 1:
            d.rounded_rectangle((268, 678, 812, 1372), radius=30, fill=(20, 16, 12, 220), outline=(245, 158, 11, 220), width=3)
            ov.paste(demo_img.resize((520, 670), Image.Resampling.LANCZOS).convert("RGBA"), (280, 690))
    else:
        if app_img:
            d.rounded_rectangle((198, 268, 882, 1382), radius=38, fill=(28, 22, 18, 230), outline=(245, 158, 11, 255), width=4)
            ov.paste(app_img.resize((660, 1090), Image.Resampling.LANCZOS).convert("RGBA"), (210, 280))

    words = beat_text.split()
    lines, fs = [], 34
    for size in range(34, 17, -2):
        fs = size
        font = ImageFont.truetype(f_bold, fs)
        lines, cur = [], ""
        for word in words:
            candidate = f"{cur} {word}".strip()
            bounds = d.textbbox((0, 0), candidate, font=font)
            if bounds[2] - bounds[0] > W - 150 and cur:
                lines.append(cur)
                cur = word
            else:
                cur = candidate
        if cur:
            lines.append(cur)
        if len(lines) <= 3:
            break
    if len(lines) > 3:
        lines = lines[:3]
        lines[2] = lines[2].rstrip(" .,;:") + "…"
    sub_font = ImageFont.truetype(f_bold, fs)
    line_height = fs + 10
    bh = 36 + len(lines) * line_height
    by = 1580 - bh // 2
    d.rounded_rectangle((64, by, W - 64, by + bh), radius=24, fill=(14, 11, 9, 235), outline=(92, 72, 50, 255), width=2)
    for li, ln in enumerate(lines):
        bb = d.textbbox((0, 0), ln, font=sub_font)
        d.text((W // 2 - (bb[2] - bb[0]) // 2, by + 18 + li * line_height), ln, font=sub_font, fill=(248, 250, 252, 255))

    ov.save(out_png)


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
    vol = subprocess.run(["ffmpeg", "-i", str(mp4), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    mean_db = -30.0
    for ln in vol.splitlines():
        if "mean_volume:" in ln:
            mean_db = float(ln.split("mean_volume:")[1].split("dB")[0].strip())
    if mean_db < -55.0:
        raise RuntimeError(f"QA FAILED: audio too quiet ({mean_db} dB)")
    _chk_png = str(mp4) + ".qa_frame.png"
    subprocess.run(["ffmpeg", "-y", "-ss", "2", "-i", str(mp4), "-frames:v", "1", _chk_png], capture_output=True)
    if os.path.exists(_chk_png):
        from PIL import Image, ImageStat
        _st = ImageStat.Stat(Image.open(_chk_png).convert("RGB"))
        os.remove(_chk_png)
        if sum(_st.mean) / 3.0 < 16.0 or max(_st.stddev) < 10.0:
            raise RuntimeError(f"QA FAILED: black/blank frame detected (mean={sum(_st.mean)/3:.1f}, std={max(_st.stddev):.1f})")
    qa_summary = f"{w}x{h} 30fps, dur={dur:.1f}s, mean_vol={mean_db:.1f} dB, size={mp4.stat().st_size // 1024} KB"
    print(f"QA PASSED: {qa_summary}")
    return qa_summary


def upload_youtube(mp4: Path, title: str, description: str):
    data = urllib.parse.urlencode({
        "client_id": os.environ["YOUTUBE_CLIENT_ID"],
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    })
    _tok = json.loads(subprocess.run(["curl", "-sS", "-X", "POST", "https://oauth2.googleapis.com/token", "-H", "Content-Type: application/x-www-form-urlencoded", "-d", data], capture_output=True, text=True, check=True).stdout)

    if "access_token" not in _tok:

        raise RuntimeError(f"YouTube OAuth failed: {_tok}")

    at = _tok["access_token"]
    _ch_raw = subprocess.run(["curl", "-sS", "-H", f"Authorization: Bearer {at}", "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true"], capture_output=True, text=True, check=True).stdout
    _ch_items = json.loads(_ch_raw).get("items", [])
    _ch_id = _ch_items[0]["id"] if _ch_items else "NONE"
    _ch_title = _ch_items[0]["snippet"].get("title", "?") if _ch_items else "NONE"
    if _ch_id != "UCnRFomCfGaUZC37W98h6ouw":
        raise RuntimeError(f"WRONG CHANNEL: expected UCnRFomCfGaUZC37W98h6ouw, got {_ch_title} ({_ch_id})")
    # Live YouTube RSS duplicate-title guard (blocks race-condition duplicates)
    try:
        import xml.etree.ElementTree as _ET
        _rss_req = urllib.request.Request(
            "https://www.youtube.com/feeds/videos.xml?channel_id=UCnRFomCfGaUZC37W98h6ouw",
            headers={"User-Agent": "Mozilla/5.0 (compatible; BarMX-Kai/1.0)"},
        )
        _rss_xml = urllib.request.urlopen(_rss_req, timeout=12).read()
        _root = _ET.fromstring(_rss_xml)
        _ns = {"a": "http://www.w3.org/2005/Atom"}
        _norm = " ".join(title.lower().split())
        for _entry in _root.findall("a:entry", _ns)[:10]:
            _t = (_entry.findtext("a:title", "", _ns) or "").strip()
            if " ".join(_t.lower().split()) == _norm:
                raise RuntimeError(f"ABORT DUPLICATE UPLOAD: title already live on YouTube RSS: {_t}")
    except RuntimeError:
        raise
    except Exception as _re:
        print(f"[rss-guard] skipped: {_re}")

    meta = {
        "snippet": {
            "title": title[:98],
            "description": __import__("seo_packaging_agent", fromlist=["ensure_hashtags"]).ensure_hashtags(description[:4900], "barmx", is_short=True),
            "tags": ["barmanagement", "bartender", "barowner", "pourcost", "barinventory", "hospitality", "restaurantowner", "cocktailbar", "menucosting", "drinkcosting", "barmx", "shorts"],
            "categoryId": "28",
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

    _vid = up.get("id", "")
    if _vid:
        try:
            import subprocess as _sp
            from thumb_and_audio_utils import build_hq_thumbnail, upload_youtube_thumbnail
            _fr = str(mp4) + "_thumb_bg.jpg"
            _th = str(mp4) + "_thumb.jpg"
            _sp.run(["ffmpeg", "-y", "-ss", "2", "-i", str(mp4), "-frames:v", "1", "-q:v", "2", _fr], capture_output=True)
            build_hq_thumbnail(_fr, title[:70], _th, is_arabic=False, accent="#f59e0b", badge="BARMX")
            _ok = upload_youtube_thumbnail(at, _vid, _th)
            print(f"THUMB_UPLOADED({_vid}): {_ok}")
        except Exception as _te:
            print(f"THUMB_WARN: {_te}")
    return f"https://youtube.com/shorts/{up['id']}"




_BARMX_USED_VIDEOS_RUN = set()
_BARMX_VID_HIST = Path("data/used_pixabay_video_ids.json")

def _load_broll_hist():
    try:
        if _BARMX_VID_HIST.exists():
            d = json.loads(_BARMX_VID_HIST.read_text(encoding="utf-8"))
            if isinstance(d, list):
                return [int(x) for x in d if str(x).isdigit()]
    except Exception:
        pass
    return []

def _save_broll_hist(ids):
    try:
        _BARMX_VID_HIST.parent.mkdir(parents=True, exist_ok=True)
        _BARMX_VID_HIST.write_text(json.dumps(ids[-600:]), encoding="utf-8")
    except Exception:
        pass

_BARMX_USED_VIDEOS_RUN = set()
_BARMX_VID_HIST = Path("data/used_pixabay_video_ids.json")
_BARMX_STOP = {
    "wide", "establishing", "shot", "shots", "close", "closeup", "medium", "aerial",
    "angle", "frame", "film", "cinema", "cinematic", "scene", "view", "focus",
    "camera", "lens", "vertical", "horizontal", "portrait", "landscape", "ratio",
    "moody", "luxury", "macro", "photography", "amber", "lighting", "light", "dark",
    "warm", "soft", "glow", "with", "and", "the", "for", "from", "that", "this",
    "into", "over", "under", "very", "text", "watermark", "logo", "blurry", "high",
    "quality", "contrast", "style", "aesthetic", "background", "foreground",
}

def _barmx_scene_query(raw_text, max_words=2):
    words = re.findall(r"[A-Za-z]{3,}", (raw_text or "").lower())
    picked, seen = [], set()
    for w in words:
        if w in _BARMX_STOP or w in seen:
            continue
        seen.add(w)
        picked.append(w)
        if len(picked) >= max_words:
            break
    return " ".join(picked)

def _load_broll_hist():
    try:
        if _BARMX_VID_HIST.exists():
            d = json.loads(_BARMX_VID_HIST.read_text(encoding="utf-8"))
            if isinstance(d, list):
                return [int(x) for x in d if str(x).isdigit()]
    except Exception:
        pass
    return []

def _save_broll_hist(ids):
    try:
        _BARMX_VID_HIST.parent.mkdir(parents=True, exist_ok=True)
        _BARMX_VID_HIST.write_text(json.dumps(ids[-600:]), encoding="utf-8")
    except Exception:
        pass

def fetch_pixabay_broll(query, out_mp4, idx=0, min_w=1080):
    import random as _r
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        return False
    rng = _r.SystemRandom()
    hist = _load_broll_hist()
    used = set(hist) | _BARMX_USED_VIDEOS_RUN

    # Scene-first keywords (match the actual narration/beat)
    q_scene_2 = _barmx_scene_query(query, 2)
    q_scene_1 = _barmx_scene_query(query, 1)

    # Cohesive BarMX dark-amber hospitality fallback only if exact scene is exhausted
    on_brand_fallbacks = [
        "cocktail pouring dark",
        "bartender bar night",
        "whiskey glass ice",
        "bar counter lights",
        "cocktail shaker dark",
        "restaurant kitchen dark",
        "wine bottle pouring",
        "bar glasses amber",
    ]
    rng.shuffle(on_brand_fallbacks)

    candidates = []
    for q in [q_scene_2, q_scene_1, query.strip()[:40]] + on_brand_fallbacks[:4]:
        if q and q not in candidates:
            candidates.append(q)

    for strict in (True, False):
        for q in candidates:
            try:
                page = rng.randint(1, 3)
                url = (
                    f"https://pixabay.com/api/videos/?key={urllib.parse.quote(key)}"
                    f"&q={urllib.parse.quote(q)}&per_page=30&page={page}&safesearch=true"
                )
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    hits = json.loads(r.read().decode("utf-8")).get("hits") or []
                if not hits and page > 1:
                    url1 = (
                        f"https://pixabay.com/api/videos/?key={urllib.parse.quote(key)}"
                        f"&q={urllib.parse.quote(q)}&per_page=30&page=1&safesearch=true"
                    )
                    req1 = urllib.request.Request(url1, headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(req1, timeout=20) as r1:
                        hits = json.loads(r1.read().decode("utf-8")).get("hits") or []
                if not hits:
                    continue
                rng.shuffle(hits)
                if strict:
                    hits = [h for h in hits if int(h.get("id") or 0) not in used]
                if not hits:
                    continue
                for h in hits[:4]:
                    vid_id = int(h.get("id") or 0)
                    pick = h.get("videos") or {}
                    chosen = None
                    for sz in ("large", "medium", "small"):
                        cand = pick.get(sz) or {}
                        if cand.get("url") and int(cand.get("width") or 0) >= (min_w if sz == "large" else 640):
                            chosen = cand["url"]
                            break
                    if not chosen:
                        continue
                    vreq = urllib.request.Request(chosen, headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(vreq, timeout=40) as vr:
                        data = vr.read()
                    if len(data) < 40000:
                        continue
                    Path(out_mp4).write_bytes(data)
                    if vid_id:
                        _BARMX_USED_VIDEOS_RUN.add(vid_id)
                        if vid_id not in used:
                            hist.append(vid_id)
                            _save_broll_hist(hist)
                    print(f"Pixabay B-roll OK (q={q!r}, id={vid_id}, p={page}, strict={strict}): {len(data)} bytes")
                    return True
            except Exception as e:
                print(f"Pixabay B-roll skipped ({q}): {e}")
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


def main():
    published_list = fetch_published_history()
    topic, approved_row_id = select_fresh_topic(published_list)
    story = groq_story(topic, published_list)

    asyncio.run(capture_app_screens())
    app_img = Image.open(WORK / "app_screen.png").convert("RGB") if (WORK / "app_screen.png").exists() else None
    demo_img = Image.open(WORK / "demo_screen.png").convert("RGB") if (WORK / "demo_screen.png").exists() else None

    beats = story["beats"][:4]
    prompts = story.get("scene_prompts") or [
        "bartender pouring craft cocktail with jigger in dimly lit bar",
        "rows of backlit liquor bottles behind rustic wood bar",
        "modern bar manager checking tablet inventory at night",
        "happy hospitality team clinking glasses after smooth shift",
    ]
    beat_mp3s, cues, total_dur = asyncio.run(build_tts(beats))

    music = WORK / "bg.wav"
    make_bar_groove_and_ambience(music, total_dur + 4.0)
    whoosh = WORK / "whoosh.wav"
    make_whoosh_sfx(whoosh)
    particles_mp4 = WORK / "barmx_bokeh.mp4"
    make_ambient_particles_mp4(particles_mp4, W, H, fps=FPS, dur=6.0, rgb=(245, 178, 72), count=24, seed=29)

    motion_presets = [
        "z='min(zoom+0.00045,1.09)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
        "z='if(lte(zoom,1.0),1.09,max(1.0,zoom-0.00045))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
        "z='min(zoom+0.00040,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
        "z='if(lte(zoom,1.0),1.08,max(1.0,zoom-0.00040))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
    ]

    seg_videos = []
    for idx, beat_txt in enumerate(beats):
        bg_png = WORK / f"bar_bg_{idx}.png"
        ov_png = WORK / f"bar_ov_{idx}.png"
        fetch_bar_scene(prompts[idx % len(prompts)], bg_png, idx)
        make_beat_overlay(story, idx, beat_txt, app_img, demo_img, ov_png)

        dur = cues[idx][1] - cues[idx][0] + 0.35
        frames = int(dur * FPS) + 2
        zp = f"z='1+0.045*on/{max(2, frames)}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        px_queries = ["cocktail pouring", "bartender bar", "whiskey ice glass", "night bar drinks", "restaurant kitchen chef", "espresso coffee pouring", "barista cafe latte", "wine bottle pouring", "cocktail shaker ice", "chef cooking flame", "fine dining plate", "glasses bar shelf", "craft cocktail garnish", "restaurant dining room", "champagne glass bubbles", "wine cellar barrels"]; random.shuffle(px_queries)
        px_mp4 = WORK / f"px_bar_{idx}.mp4"
        use_px = False  # keep cohesive scene-matched visuals
        seg_mp4 = WORK / f"seg_{idx}.mp4"

        _bg = f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1," if use_px else f"[0:v]scale=3240:5760:flags=lanczos,zoompan={zp}:d={frames}:s={W}x{H}:fps={FPS},setsar=1,"
        vf = (
            _bg +
            f"eq=brightness=0.0:contrast=1.12:saturation=1.14,"
            f"colorbalance=rs=0.05:gs=0.01:bs=-0.06:rm=0.03:bm=-0.04,"
            f"vignette=PI/4.2,unsharp=3:3:0.30,"
            f"fade=t=in:st=0:d=0.22,fade=t=out:st={max(0.2, dur - 0.22):.2f}:d=0.22[bg];"
            f"[bg]format=yuv420p[bgf];[bgf]format=gbrp[bgfr];[5:v]format=gbrp[p5r];[bgfr][p5r]blend=all_mode=screen:all_opacity=0.40:shortest=1,format=yuv420p[bg_fx];[bg_fx][1:v]overlay=0:0:shortest=1[vid0];color=c=0xD4A359:s={W}x8:r={FPS}:d={dur:.2f}[bar];[vid0][bar]overlay=x='-w+(w*t/{max(0.5, dur):.2f})':y=H-14:shortest=1[vid]"
        )
        af = (
            "[2:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[voice0][key];"
            "[voice0]apad=pad_dur=0.20,highpass=f=70,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[v];"
            "[3:a]aformat=sample_rates=48000:channel_layouts=stereo,lowpass=f=7500,volume=0.28[m0];"
            "[m0][key]sidechaincompress=threshold=0.035:ratio=3.2:attack=25:release=420:makeup=1.1[m];"
            "[4:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=0.42[sfx];"
            "[v][m][sfx]amix=inputs=3:duration=first:normalize=0[a]"
        )
        subprocess.run([
            "ffmpeg", "-y",
            *(["-stream_loop", "-1", "-i", str(px_mp4)] if use_px else ["-i", str(bg_png)]),
            "-loop", "1", "-i", str(ov_png),
            "-i", str(beat_mp3s[idx]),
            "-stream_loop", "-1", "-i", str(music),
            "-i", str(whoosh),
            "-stream_loop", "-1", "-i", str(particles_mp4),
            "-filter_complex", f"{vf};{af}",
            "-map", "[vid]", "-map", "[a]", "-t", f"{dur:.2f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-tune", "grain", "-video_track_timescale", "15360",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", str(seg_mp4),
        ], check=True)
        seg_videos.append(seg_mp4)

    seg_durs = [cues[i][1] - cues[i][0] + 0.35 for i in range(len(seg_videos))]
    xf_dur = 0.40
    transitions = ["smoothleft", "zoomin", "wipeleft", "smoothup", "circleopen", "dissolve"]
    v_filters, a_filters = [], []
    cur_v, cur_a = "0:v", "0:a"
    offset = seg_durs[0] - xf_dur
    for i in range(1, len(seg_videos)):
        nv, na = f"vxf{i}", f"axf{i}"
        tr = transitions[(i - 1) % len(transitions)]
        v_filters.append(f"[{cur_v}][{i}:v]xfade=transition={tr}:duration={xf_dur}:offset={max(0.1, offset):.2f}[{nv}]")
        a_filters.append(f"[{cur_a}][{i}:a]acrossfade=d={xf_dur}:c1=tri:c2=tri[{na}]")
        cur_v, cur_a = nv, na
        offset += seg_durs[i] - xf_dur
    final_cmd = ["ffmpeg", "-y"]
    for segment in seg_videos:
        final_cmd.extend(["-i", str(segment)])
    final_cmd.extend([
        "-filter_complex", ";".join(v_filters + a_filters),
        "-map", f"[{cur_v}]", "-map", f"[{cur_a}]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-tune", "grain", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", str(OUT_MP4),
    ])
    subprocess.run(final_cmd, check=True)

    require_ai_images()
    qa_summary = verify_media_qa(OUT_MP4)
    from qa_gate import enforce_qa_gate
    enforce_qa_gate(OUT_MP4, story["title"], "jigger_reel", min_dur=15.0, min_w=720, min_h=1280)
    yt_url = upload_youtube(OUT_MP4, story["title"], story["description"])
    log_production(story["title"], story["description"], topic, yt_url, qa_summary)
    if approved_row_id:
        mark_research_consumed(approved_row_id)

    tg_tok, tg_chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    subprocess.run([
        "curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{tg_tok}/sendVideo",
        "-F", f"chat_id={tg_chat}", "-F", f"video=@{OUT_MP4}",
        "-F", f"caption=🍹 تم نشر شورتس جديد على قناة BarMX JIGGER:\n{yt_url}\n\n{story['title']}\n✅ {qa_summary}",
    ], check=False)


if __name__ == "__main__":
    main()
