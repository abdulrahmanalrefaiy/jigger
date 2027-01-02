#!/usr/bin/env python3
"""Records Full HD 1080x1920 real gameplay of RideLoop 3D / Zunorik 3D with English neural VO,
royalty-free synthwave background music, and a black-screen QA gate."""
import argparse, asyncio, datetime, random, shutil, subprocess, time
from pathlib import Path

GAME_META = {
    "rideloop": {
        "url": "https://barmx.pages.dev/tideloop/",
        "scripts": [
            "Forget waiting ten minutes to queue in Fortnite. If you have thirty seconds right now, try surviving RideLoop 3D. One hand, pure neon speed, zero downloads. How far can you push before crashing? Link is right in the description.",
            "Minecraft players obsess over parkour timing, and RideLoop 3D tests that exact instinct in one lane. Blink once and your run is over. It runs straight in your browser and on Telegram. Beat my run — link below.",
            "Every gamer says their reflexes are cracked until they touch RideLoop 3D. No bots, no massive updates, just instant high-speed dodging. Hit the link in the description and test your score right now.",
        ],
    },
    "zunorik": {
        "url": "https://barmx.pages.dev/zunorik/",
        "scripts": [
            "Think Fortnite edits are fast? Try switching three neon lanes at full speed in Zunorik 3D. One wrong swipe and you are done. Zero install, straight from your phone or Telegram. Link is in the description.",
            "Minecraft speedrunners love split-second jumps, so we built Zunorik 3D for pure reaction rush. Fast, clean, and addictive in under ten seconds. Play free right now — link in the description.",
            "If you want a quick adrenaline break between ranked matches, Zunorik 3D is it. Three lanes, relentless pace, instant restart. Drop your high score after trying the link below.",
        ],
    },
}

def get_duration(path: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ], text=True).strip()
    return float(out)

def avg_brightness(video_path: Path) -> float:
    """Checks 3 sample timestamps and returns average pixel luma (0-255)."""
    dur = max(1.0, get_duration(video_path))
    samples = []
    for frac in (0.25, 0.5, 0.75):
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
    comm = edge_tts.Communicate(text, "en-US-BrianMultilingualNeural", rate="+4%", pitch="+0Hz")
    await comm.save(str(out_mp3))

def build_royalty_free_music(duration: float, out_wav: Path):
    """Generates a clean, 100% copyright-free neon synth pad + subtle pulse via ffmpeg math."""
    dur = f"{duration + 1.5:.2f}"
    expr = (
        "0.16*sin(2*PI*110*t)*(0.6+0.4*sin(2*PI*2*t))"
        "+0.10*sin(2*PI*165*t)*(0.5+0.5*sin(2*PI*0.5*t))"
        "+0.08*sin(2*PI*220*t)*(0.5+0.5*cos(2*PI*1*t))"
        "+0.05*sin(2*PI*330*t)*(0.4+0.6*sin(2*PI*4*t))"
    )
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", f"aevalsrc={expr}:s=48000:d={dur}",
        "-af", "lowpass=f=1800,highpass=f=55,volume=0.38",
        str(out_wav),
    ], check=True)

def capture_gameplay(url: str, play_seconds: float, tmp_dir: Path, extra_wait_ms: int = 2600) -> Path:
    shutil.rmtree(tmp_dir, ignore_errors=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright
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
            viewport={"width": 540, "height": 960},
            record_video_dir=str(tmp_dir),
            record_video_size={"width": 540, "height": 960},
            user_agent="Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36",
        )
        page = ctx.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        try:
            page.wait_for_selector("canvas", timeout=15000)
        except Exception:
            pass
        page.wait_for_timeout(extra_wait_ms)
        cx, cy = 270, 560
        page.mouse.click(cx, cy)
        page.wait_for_timeout(800)
        end = time.time() + max(14.0, min(play_seconds, 38.0))
        keys = ["ArrowLeft", "ArrowRight", "ArrowUp", "Space"]
        while time.time() < end:
            act = random.choice(["left", "right", "up", "key", "tap"])
            if act == "left":
                page.mouse.move(cx + 80, cy); page.mouse.down(); page.mouse.move(cx - 105, cy, steps=6); page.mouse.up()
            elif act == "right":
                page.mouse.move(cx - 80, cy); page.mouse.down(); page.mouse.move(cx + 105, cy, steps=6); page.mouse.up()
            elif act == "up":
                page.mouse.move(cx, cy + 90); page.mouse.down(); page.mouse.move(cx, cy - 115, steps=6); page.mouse.up()
            elif act == "tap":
                page.mouse.click(cx, cy)
            else:
                page.keyboard.press(random.choice(keys))
            page.wait_for_timeout(random.randint(280, 620))
        ctx.close()
        browser.close()
    vids = sorted(tmp_dir.glob("*.webm"), key=lambda x: x.stat().st_mtime, reverse=True)
    if not vids:
        raise RuntimeError("No gameplay video recorded")
    return vids[0]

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
    script_text = meta["scripts"][day_idx % len(meta["scripts"])]
    print(f"SCRIPT ({key}):", script_text)

    asyncio.run(make_vo(script_text, vo_mp3))
    vo_dur = get_duration(vo_mp3)
    target_dur = max(16.0, vo_dur + 1.0)
    print(f"VO_DURATION: {vo_dur:.2f}s -> TARGET_VIDEO: {target_dur:.2f}s")

    build_royalty_free_music(target_dur, music_wav)

    tmp_dir = out / "_tmp_vid"
    raw_webm = None
    luma = 0.0
    for attempt, wait_ms in enumerate((3000, 5500), start=1):
        cand = capture_gameplay(meta["url"], target_dur + 2.0, tmp_dir, extra_wait_ms=wait_ms)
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

    fade_start = max(1.0, target_dur - 1.2)
    filter_complex = (
        f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p[v];"
        f"[1:a]aresample=48000,highpass=f=70,acompressor=threshold=-18dB:ratio=2.8:attack=10:release=150:makeup=3[vo];"
        f"[2:a]volume=0.22,afade=t=out:st={fade_start:.2f}:d=1.2[bg];"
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
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "48000", "-b:a", "192k",
        "-movflags", "+faststart",
        str(final_mp4),
    ], check=True)
    out_luma = avg_brightness(final_mp4)
    print(f"RECORDED_FULLHD_MP4: {final_mp4} ({final_mp4.stat().st_size} bytes, luma={out_luma:.2f}, dur={target_dur:.2f}s)")
    if out_luma < 12.0:
        raise RuntimeError(f"Final MP4 failed black-screen QA (luma={out_luma:.2f})")
    return final_mp4

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", default="rideloop")
    args = ap.parse_args()
    build_short(args.game)
