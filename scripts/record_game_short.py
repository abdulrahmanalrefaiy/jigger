#!/usr/bin/env python3
"""Auto-plays RideLoop 3D or Zunorik 3D in 9:16 mobile portrait and records raw gameplay video for YouTube Shorts."""
import sys, time, random, shutil, subprocess
from pathlib import Path

GAME_URLS = {
    "rideloop": "https://barmx.pages.dev/tideloop/",
    "zunorik": "https://barmx.pages.dev/zunorik/",
}

def record_game(game: str = "rideloop", seconds: int = 16, out_dir: str = "public/gameplay"):
    url = GAME_URLS.get(game.lower(), GAME_URLS["rideloop"])
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    tmp_dir = out / "_tmp_vid"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--disable-blink-features=AutomationControlled", "--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader"])
        ctx = browser.new_context(viewport={"width": 414, "height": 736}, record_video_dir=str(tmp_dir), record_video_size={"width": 414, "height": 736}, user_agent="Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36")
        page = ctx.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(2000)
        cx, cy = 207, 420
        page.mouse.click(cx, cy)
        page.wait_for_timeout(700)
        end = time.time() + max(6, min(seconds, 30))
        keys = ["ArrowLeft", "ArrowRight", "ArrowUp", "Space"]
        while time.time() < end:
            act = random.choice(["left", "right", "up", "key"])
            if act == "left":
                page.mouse.move(cx + 60, cy); page.mouse.down(); page.mouse.move(cx - 80, cy, steps=5); page.mouse.up()
            elif act == "right":
                page.mouse.move(cx - 60, cy); page.mouse.down(); page.mouse.move(cx + 80, cy, steps=5); page.mouse.up()
            elif act == "up":
                page.mouse.move(cx, cy + 70); page.mouse.down(); page.mouse.move(cx, cy - 90, steps=5); page.mouse.up()
            else:
                page.keyboard.press(random.choice(keys))
            page.wait_for_timeout(random.randint(350, 750))
        ctx.close(); browser.close()
    vids = sorted(tmp_dir.glob("*.webm"), key=lambda x: x.stat().st_mtime, reverse=True)
    if not vids:
        raise RuntimeError("No gameplay video recorded")
    final_webm = out / f"{game}_short.webm"
    shutil.move(str(vids[0]), str(final_webm))
    shutil.rmtree(tmp_dir, ignore_errors=True)
    final_mp4 = out / f"{game}_short.mp4"
    if shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-y", "-i", str(final_webm), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(final_mp4)], check=False)
        if final_mp4.exists():
            print("RECORDED_MP4:", final_mp4, final_mp4.stat().st_size, "bytes"); return
    print("RECORDED_WEBM:", final_webm, final_webm.stat().st_size, "bytes")

if __name__ == "__main__":
    record_game(sys.argv[1] if len(sys.argv) > 1 else "rideloop", int(sys.argv[2]) if len(sys.argv) > 2 else 16)
