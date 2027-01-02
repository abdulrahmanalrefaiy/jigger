#!/usr/bin/env python3
"""Full HD 1080x1920 edited gameplay Short generator:
720x1280 capture -> neon color grade & unsharp -> 3-cut zoom + xfade montage
-> bold hook/CTA overlays -> English neural VO (old viral style + game promo)
-> 120 BPM copyright-free synthwave beat -> black-screen QA gate."""
import argparse, asyncio, datetime, random, shutil, subprocess, time
from pathlib import Path

GAME_META = {
    "rideloop": {
        "label": "RIDELOOP 3D",
        "url": "https://barmx.pages.dev/tideloop/",
        "episodes": [
            {
                "hook": "FORTNITE QUEUE? SKIP IT.",
                "script": (
                    "Did you know most Fortnite players waste over twenty minutes a day just waiting in lobby queues? "
                    "Pro players keep their hands warm between matches with fast reflex drills. "
                    "That is exactly why RideLoop 3D hits so hard. One hand, neon speed, zero downloads. "
                    "If you survive twenty seconds on your first try, your reflexes are legit. "
                    "Play free right now, link is in the description."
                ),
            },
            {
                "hook": "MINECRAFT REFLEX TEST",
                "script": (
                    "Minecraft speedrunners train their reaction time down to milliseconds because one late jump ruins the whole run. "
                    "RideLoop 3D packs that exact high-stakes tension into a fifteen second browser game. "
                    "No huge updates, no lobby wait, instant restart on phone or Telegram. "
                    "Think you can beat my run? Hit the link in the description and prove it."
                ),
            },
            {
                "hook": "CAN YOU SURVIVE 20s?",
                "script": (
                    "Here is a wild gaming secret: your brain reacts faster under visual rhythm than random chaos. "
                    "Watch how RideLoop 3D ramps the neon speed until one blink ends everything. "
                    "It runs free in your browser and on Telegram with zero installs. "
                    "Tap the link below and drop your highest score."
                ),
            },
        ],
    },
    "zunorik": {
        "label": "ZUNORIK 3D",
        "url": "https://barmx.pages.dev/zunorik/",
        "episodes": [
            {
                "hook": "FASTER THAN FORTNITE EDITS",
                "script": (
                    "Top Fortnite players do not win just from aim, they win from clean muscle memory under pressure. "
                    "Zunorik 3D trains that exact three-lane snap reflex in seconds. "
                    "Swipe left, swipe right, dodge every neon gate — one mistake and it is game over. "
                    "Zero downloads, instant play in your browser or Telegram. Link is right below."
                ),
            },
            {
                "hook": "PRO GAMER WARMUP",
                "script": (
                    "Ever notice how your very first ranked game of the day feels sluggish? "
                    "Warming up your focus for thirty seconds changes everything. "
                    "That is why we built Zunorik 3D — pure speed, crisp three-lane dodging, instant replay. "
                    "Play free right now using the link in the description."
                ),
            },
            {
                "hook": "1 WRONG SWIPE = OVER",
                "script": (
                    "Minecraft parkour legends live for split-second timing, and Zunorik 3D pushes that feeling even faster. "
                    "Watch the lanes tighten as the speed climbs nonstop. "
                    "It is completely free on web and Telegram with zero installs. "
                    "Hit the link below and see how long you last."
                ),
            },
        ],
    },
}

def find_font() -> str:
    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ):
        if Path(candidate).exists():
            return candidate
    if shutil.which("fc-match"):
        try:
            p = subprocess.check_output(["fc-match", "-f", "%{file}", "DejaVu Sans:bold"], text=True).strip()
            if p and Path(p).exists():
                return p
        except Exception:
            pass
    return ""

def esc_dt(text: str) -> str:
    return text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'").replace(",", "\\,")

def get_duration(path: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ], text=True).strip()
    return float(out)

def avg_brightness(video_path: Path) -> float:
    dur = max(1.0, get_duration(video_path))
    samples = []
    for frac in (0.2, 0.5, 0.8):
        raw = subprocess.check_output([
            "ffmpeg", "-v", "error", "-ss", f"{dur * frac:.2f}",
            "-i", str(video_path), "-frames:v", "1",
            "-vf", "scale=64:64,format=gray", "-f", "rawvideo", "pipe:1",
        ])
        if raw:
            samples.append(sum(raw) / len(raw))
    return sum(samples) / len(samples) if samples else 0.0

async def make_vo(text: str, out_mp3: Path):
    import edge_tts
    comm = edge_tts.Communicate(text, "en-US-BrianMultilingualNeural", rate="+6%", pitch="+0Hz")
    await comm.save(str(out_mp3))

def build_gaming_synthwave(duration: float, out_wav: Path):
    """120 BPM copyright-free gaming synthwave beat (kick pulse + bassline + neon arp + pad)."""
    dur = f"{duration + 1.5:.2f}"
    # Beat = 0.5s (120 BPM). Kick envelope, pulsing bass, subtle neon arp
    expr = (
        "0.30*sin(2*PI*(55+65*exp(-18*mod(t,0.5)))*t)*exp(-7*mod(t,0.5))"
        "+0.18*sin(2*PI*if(lt(mod(t,4),2),55,if(lt(mod(t,4),3),65.41,73.42))*t)*(0.55+0.45*sin(2*PI*4*t))"
        "+0.10*sin(2*PI*if(lt(mod(t,1),0.25),220,if(lt(mod(t,1),0.5),261.63,if(lt(mod(t,1),0.75),329.63,392.0)))*t)*exp(-5*mod(t,0.25))"
        "+0.06*sin(2*PI*440*t)*(0.5+0.5*sin(2*PI*0.5*t))"
    )
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d={dur}",
        "-af", "lowpass=f=2400,highpass=f=42,acompressor=threshold=-16dB:ratio=2.5,volume=0.45",
        str(out_wav),
    ], check=True)

def capture_gameplay(url: str, play_seconds: float, tmp_dir: Path, extra_wait_ms: int = 3000) -> tuple[Path, float]:
    """Starts REAL gameplay by clicking #btn-play, verifying #hud appears, and auto-retrying on Game Over.
    Returns (raw_webm_path, start_offset_seconds) so home screen is trimmed out completely."""
    shutil.rmtree(tmp_dir, ignore_errors=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright
    start_offset = 0.0
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--enable-webgl",
                "--ignore-gpu-blocklist",
                "--use-gl=angle",
                "--use-angle=swiftshader",
            ],
        )
        ctx = browser.new_context(
            viewport={"width": 720, "height": 1280},
            record_video_dir=str(tmp_dir),
            record_video_size={"width": 720, "height": 1280},
            user_agent="Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36",
        )
        page = ctx.new_page()
        t0 = time.time()
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        try:
            page.wait_for_selector("canvas", timeout=15000)
        except Exception:
            pass
        page.wait_for_timeout(extra_wait_ms)

        # Switch UI to English if Arabic button is visible
        try:
            lang_btn = page.locator("#btn-lang")
            if lang_btn.count() > 0:
                txt = (lang_btn.first.inner_text() or "").strip().upper()
                if txt == "EN":
                    lang_btn.first.click(force=True)
                    page.wait_for_timeout(250)
        except Exception:
            pass

        # Click REAL #btn-play and wait until #screen-home is hidden
        started = False
        for _ in range(4):
            try:
                play_btn = page.locator("#btn-play")
                if play_btn.count() > 0 and play_btn.first.is_visible():
                    play_btn.first.click(force=True)
                    page.wait_for_timeout(450)
                home_hidden = page.evaluate("""() => {
                    const h = document.getElementById('screen-home');
                    const hud = document.getElementById('hud');
                    return (!h || h.classList.contains('hidden')) && (!hud || !hud.classList.contains('hidden'));
                }""")
                if home_hidden:
                    started = True
                    break
            except Exception:
                pass
            page.wait_for_timeout(350)
        start_offset = max(0.0, (time.time() - t0) + 0.35)
        print(f"GAME_STARTED: {started} | trim_offset={start_offset:.2f}s")

        # Actively play real controls + auto-click #btn-retry if Game Over appears
        cx, cy = 360, 720
        end = time.time() + max(20.0, min(play_seconds, 44.0))
        keys = ["ArrowLeft", "ArrowRight", "ArrowUp", "Space"]
        while time.time() < end:
            try:
                retry_vis = page.evaluate("""() => {
                    const ov = document.getElementById('screen-over');
                    return Boolean(ov && !ov.classList.contains('hidden'));
                }""")
                if retry_vis:
                    page.locator("#btn-retry").click(force=True)
                    page.wait_for_timeout(350)
                    continue
            except Exception:
                pass
            act = random.choice(["left", "right", "up", "key"])
            if act == "left":
                page.mouse.move(cx + 120, cy); page.mouse.down(); page.mouse.move(cx - 150, cy, steps=6); page.mouse.up()
            elif act == "right":
                page.mouse.move(cx - 120, cy); page.mouse.down(); page.mouse.move(cx + 150, cy, steps=6); page.mouse.up()
            elif act == "up":
                page.mouse.move(cx, cy + 120); page.mouse.down(); page.mouse.move(cx, cy - 160, steps=6); page.mouse.up()
            else:
                page.keyboard.press(random.choice(keys))
            page.wait_for_timeout(random.randint(240, 520))
        ctx.close()
        browser.close()
    vids = sorted(tmp_dir.glob("*.webm"), key=lambda x: x.stat().st_mtime, reverse=True)
    if not vids:
        raise RuntimeError("No gameplay video recorded")
    return vids[0], start_offset

def build_short(game: str = "rideloop", out_dir: str = "public/gameplay") -> Path:
    key = game.lower().strip()
    if key not in GAME_META:
        key = "rideloop"
    meta = GAME_META[key]
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    vo_mp3 = out / f"{key}_vo.mp3"
    music_wav = out / f"{key}_music.wav"
    final_mp4 = out / f"{key}_short.mp4"

    day_idx = datetime.datetime.utcnow().toordinal()
    ep = meta["episodes"][day_idx % len(meta["episodes"])]
    print(f"HOOK ({key}):", ep["hook"])
    print(f"SCRIPT ({key}):", ep["script"])

    asyncio.run(make_vo(ep["script"], vo_mp3))
    vo_dur = get_duration(vo_mp3)
    target_dur = max(18.0, vo_dur + 1.1)
    print(f"VO_DURATION: {vo_dur:.2f}s -> TARGET_VIDEO: {target_dur:.2f}s")

    build_gaming_synthwave(target_dur, music_wav)

    tmp_dir = out / "_tmp_vid"
    raw_webm = None
    luma = 0.0
    start_offset = 0.0
    for attempt, wait_ms in enumerate((3000, 5500), start=1):
        cand, start_offset = capture_gameplay(meta["url"], target_dur + 5.0, tmp_dir, extra_wait_ms=wait_ms)
        luma = avg_brightness(cand)
        print(f"QA_LUMA attempt {attempt}: {luma:.2f}")
        if luma >= 12.0:
            raw_webm = cand
            break
    if raw_webm is None:
        raise RuntimeError(f"Black-screen QA Gate blocked upload (avg luma={luma:.2f})")

    final_webm = out / f"{key}_short.webm"
    shutil.move(str(raw_webm), str(final_webm))
    shutil.rmtree(tmp_dir, ignore_errors=True)

    # 3-cut dynamic montage with subtle zoom punch-ins + xfade transitions
    src_dur = get_duration(final_webm)
    xf = 0.25
    seg_len = (target_dur + 2 * xf) / 3.0
    base = min(start_offset, max(0.0, src_dur - target_dur - 1.0))
    span = max(1.0, src_dur - base - seg_len)
    s1_start = base
    s2_start = min(base + span * 0.45, max(base, src_dur - seg_len - 0.3))
    s3_start = min(base + span * 0.85, max(base, src_dur - seg_len - 0.1))
    o1 = seg_len - xf
    o2 = o1 + seg_len - xf

    grade = "eq=contrast=1.12:saturation=1.24:brightness=0.02,unsharp=5:5:0.75:5:5:0.0,fps=30,format=yuv420p"
    font = find_font()
    overlays = ""
    if font:
        fp = esc_dt(font)
        hk = esc_dt(ep["hook"])
        lb = esc_dt(meta["label"])
        cta_start = max(1.0, target_dur - 3.6)
        overlays = (
            f",drawtext=fontfile={fp}:text='{hk}':fontsize=58:fontcolor=white:borderw=5:bordercolor=black@0.85:"
            f"box=1:boxcolor=#00E5FF@0.32:boxborderw=18:x=(w-text_w)/2:y=190:enable='between(t,0,3.2)'"
            f",drawtext=fontfile={fp}:text='{lb}':fontsize=34:fontcolor=#7CFFB2:borderw=3:bordercolor=black@0.8:"
            f"x=(w-text_w)/2:y=115:enable='between(t,3.2,{cta_start:.2f})'"
            f",drawtext=fontfile={fp}:text='PLAY FREE  •  LINK BELOW':fontsize=50:fontcolor=white:borderw=5:bordercolor=black@0.9:"
            f"box=1:boxcolor=#FF2E93@0.42:boxborderw=16:x=(w-text_w)/2:y=h-330:enable='gte(t,{cta_start:.2f})'"
        )

    fade_start = max(1.0, target_dur - 1.2)
    filter_complex = (
        f"[0:v]trim={s1_start:.2f}:{s1_start+seg_len:.2f},setpts=PTS-STARTPTS,"
        f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,{grade}[v1];"
        f"[0:v]trim={s2_start:.2f}:{s2_start+seg_len:.2f},setpts=PTS-STARTPTS,"
        f"scale=1160:2062:force_original_aspect_ratio=increase,crop=1080:1920,{grade}[v2];"
        f"[0:v]trim={s3_start:.2f}:{s3_start+seg_len:.2f},setpts=PTS-STARTPTS,"
        f"scale=1120:1990:force_original_aspect_ratio=increase,crop=1080:1920,{grade}[v3];"
        f"[v1][v2]xfade=transition=smoothleft:duration={xf}:offset={o1:.2f}[v12];"
        f"[v12][v3]xfade=transition=fadeblack:duration={xf}:offset={o2:.2f}{overlays},"
        f"fade=t=out:st={fade_start:.2f}:d=1.0[v];"
        f"[1:a]aresample=48000,highpass=f=70,acompressor=threshold=-18dB:ratio=3.0:attack=10:release=150:makeup=3.5[vo];"
        f"[2:a]volume=0.20,afade=t=out:st={fade_start:.2f}:d=1.2[bg];"
        f"[vo][bg]amix=inputs=2:duration=first:dropout_transition=2,alimiter=limit=0.92[a]"
    )
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(final_webm),
        "-i", str(vo_mp3),
        "-i", str(music_wav),
        "-filter_complex", filter_complex,
        "-map", "[v]", "-map", "[a]",
        "-t", f"{target_dur:.2f}",
        "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "48000", "-b:a", "192k",
        "-movflags", "+faststart",
        str(final_mp4),
    ], check=True)
    out_luma = avg_brightness(final_mp4)
    print(f"EDITED_FULLHD_MP4: {final_mp4} ({final_mp4.stat().st_size} bytes, luma={out_luma:.2f}, dur={target_dur:.2f}s, font={'YES' if font else 'NONE'})")
    if out_luma < 12.0:
        raise RuntimeError(f"Final MP4 failed black-screen QA (luma={out_luma:.2f})")
    return final_mp4

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="")
    ap.add_argument("--label", default="")
    ap.add_argument("--game", default="rideloop")
    args = ap.parse_args()
    build_short(args.game)
