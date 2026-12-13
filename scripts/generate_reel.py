#!/usr/bin/env python3
"""
BarMX / JIGGER — Autonomous Realistic 9:16 Reel Generator (Zero Gemini Credits)
Generates a realistic 1080x1920 MP4 Reel with neural voiceover (edge-tts),
frame-synced subtitles, realistic bar-floor storytelling, and BarMX UI motion graphics,
then sends the playable MP4 directly to Telegram.
"""

import asyncio
import json
import math
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
FPS = 30

# Fonts
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
FONT_DISPLAY = "/usr/share/fonts/truetype/remy-style-packs/BebasNeue-Regular.ttf"
if not os.path.exists(FONT_DISPLAY):
    FONT_DISPLAY = FONT_BOLD

# Colors (BarMX Dark Espresso & Amber)
BG_DARK = (11, 8, 6)
CARD_BG = (22, 18, 15)
CARD_BORDER = (56, 44, 34)
AMBER = (245, 158, 11)
AMBER_SOFT = (251, 191, 36)
RED_ALERT = (239, 68, 68)
GREEN_OK = (34, 197, 94)
WHITE = (248, 250, 252)
MUTED = (168, 162, 158)

SCRIPT_BEATS = [
    {
        "id": "hook",
        "text": "It is two a.m. after a twelve-hour Friday shift, and you are eyeballing eighteen open bottles on a clipboard.",
    },
    {
        "id": "problem",
        "text": "One bartender free-pours sixty mils instead of forty-five during the rush. Across eighty cocktails this weekend, that is one point two liters gone. One hundred forty-two dollars vanished before Monday.",
    },
    {
        "id": "solution",
        "text": "Open BarMX Jigger on your phone. Tap the bottle level in two seconds, track live pour cost per drink, catch low syrup par alerts early, and export your shift sheet in one tap.",
    },
    {
        "id": "cta",
        "text": "Stop guessing at two a.m. Start your two-month free trial at barmx dot pages dot dev.",
    },
]

OUT_DIR = Path("/working_dir/c_e67147394ce3d083/artifacts/file_generation/ttl=63d/output")
WORK_DIR = Path("/tmp/barmx_reel_build")
OUT_MP4 = OUT_DIR / "barmx_reel_2am_pour_cost.mp4"


def fnt(path, size):
    return ImageFont.truetype(path, size)


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def parse_vtt_time(ts: str) -> float:
    ts = ts.strip().replace(",", ".")
    parts = ts.split(":")
    if len(parts) == 3:
        h, m, s = parts
        return int(h) * 3600 + int(m) * 60 + float(s)
    m, s = parts
    return int(m) * 60 + float(s)


def parse_vtt(vtt_path: Path):
    cues = []
    content = vtt_path.read_text(encoding="utf-8")
    blocks = re.split(r"\n\s*\n", content)
    for b in blocks:
        lines = [ln.strip() for ln in b.splitlines() if ln.strip()]
        for i, ln in enumerate(lines):
            if "-->" in ln:
                start_s, end_s = ln.split("-->")
                txt = " ".join(lines[i + 1 :]).strip()
                txt = re.sub(r"<[^>]+>", "", txt)
                if txt:
                    cues.append((parse_vtt_time(start_s), parse_vtt_time(end_s), txt))
                break
    return cues


def build_audio_and_cues():
    from gtts import gTTS

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    cues = []
    beat_files = []
    cur_t = 0.0

    for idx, beat in enumerate(SCRIPT_BEATS):
        raw_mp3 = WORK_DIR / f"beat_{idx}_raw.mp3"
        fast_mp3 = WORK_DIR / f"beat_{idx}.mp3"
        tts = gTTS(text=beat["text"], lang="en", tld="com", slow=False)
        tts.save(str(raw_mp3))
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(raw_mp3),
                "-af", "atempo=1.12,equalizer=f=180:width_type=h:width=120:g=3,acompressor=threshold=-18dB:ratio=3:attack=10:release=100",
                str(fast_mp3),
            ],
            capture_output=True,
            check=True,
        )
        res = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(fast_mp3)],
            capture_output=True, text=True, check=True,
        )
        dur = float(res.stdout.strip())
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", beat["text"]) if s.strip()]
        total_words = max(1, sum(len(s.split()) for s in sentences))
        st = cur_t
        for s in sentences:
            sd = dur * (len(s.split()) / total_words)
            cues.append((st, st + sd, s))
            st += sd
        cur_t += dur
        beat_files.append(fast_mp3)

    concat_txt = WORK_DIR / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{bf}'" for bf in beat_files), encoding="utf-8")
    audio_path = WORK_DIR / "voice.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(audio_path)],
        capture_output=True,
        check=True,
    )
    return audio_path, cur_t, cues


def make_base_bg():
    img = Image.new("RGB", (W, H), BG_DARK)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    # Warm amber bar spotlight top-center & bottom-left
    for r, alpha in [(520, 26), (360, 32), (200, 36)]:
        gd.ellipse((W // 2 - r, 340 - r, W // 2 + r, 340 + r), fill=(245, 158, 11, alpha))
    for r, alpha in [(420, 18), (240, 22)]:
        gd.ellipse((140 - r, 1580 - r, 140 + r, 1580 + r), fill=(217, 119, 6, alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(70))
    img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")

    # Subtle architectural grid lines
    d = ImageDraw.Draw(img)
    for x in range(0, W, 90):
        d.line([(x, 0), (x, H)], fill=(20, 16, 13), width=1)
    for y in range(0, H, 90):
        d.line([(0, y), (W, y)], fill=(20, 16, 13), width=1)
    return img


BASE_BG = make_base_bg()


def draw_rounded_card(draw, box, radius=28, fill=CARD_BG, outline=CARD_BORDER, width=2):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def draw_wrapped_text(draw, text, x, y, font, fill, max_width, line_spacing=12, align="left"):
    words = text.split()
    lines = []
    cur = ""
    for w in words:
        test = (cur + " " + w).strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)

    cy = y
    for ln in lines:
        bbox = draw.textbbox((0, 0), ln, font=font)
        lw = bbox[2] - bbox[0]
        lh = bbox[3] - bbox[1]
        lx = x if align == "left" else x - lw // 2
        draw.text((lx, cy), ln, font=font, fill=fill)
        cy += lh + line_spacing
    return cy


def render_frame(t: float, total_dur: float, cues):
    frame = BASE_BG.copy()
    d = ImageDraw.Draw(frame)

    # Top brand header pill
    draw_rounded_card(d, (72, 74, 430, 132), radius=28, fill=(28, 22, 18), outline=(72, 54, 38), width=2)
    d.ellipse((96, 94, 114, 112), fill=AMBER)
    d.text((128, 88), "BARMX · JIGGER", font=fnt(FONT_MONO, 24), fill=AMBER_SOFT)

    # Progress bar top
    prog = min(1.0, t / total_dur)
    d.rounded_rectangle((72, 48, W - 72, 56), radius=4, fill=(38, 30, 24))
    d.rounded_rectangle((72, 48, 72 + int((W - 144) * prog), 56), radius=4, fill=AMBER)

    # Scene timings proportional to actual voice duration
    s1_end = total_dur * 0.23
    s2_end = total_dur * 0.54
    s3_end = total_dur * 0.86

    # SCENE 1: 2:00 AM Shift Count Clipboard Trap
    if t < s1_end:
        st = ease_out(t / 0.5)
        draw_rounded_card(d, (72, 190, 390, 246), radius=18, fill=(55, 20, 20), outline=RED_ALERT, width=2)
        d.text((98, 204), "02:04 AM · FRIDAY CLOSE", font=fnt(FONT_MONO, 21), fill=(254, 202, 202))

        draw_wrapped_text(
            d,
            "18 OPEN BOTTLES. ONE TIRED CLIPBOARD.",
            72,
            280,
            fnt(FONT_DISPLAY, 86),
            WHITE,
            W - 144,
            line_spacing=6,
        )

        # Realistic Clipboard / Bottle Count Card
        cy = 510 + int((1 - st) * 40)
        draw_rounded_card(d, (72, cy, W - 72, cy + 620), radius=34, fill=(24, 20, 17), outline=(75, 58, 42), width=2)
        d.text((112, cy + 36), "END-OF-SHIFT EYEBALL COUNT", font=fnt(FONT_MONO, 24), fill=MUTED)
        d.line([(112, cy + 84), (W - 112, cy + 84)], fill=(48, 38, 30), width=2)

        bottles = [
            ("Jameson Irish 700ml", "~40% left?", "-$38.00"),
            ("Hendrick's Gin 700ml", "~55% left?", "-$46.00"),
            ("Giffard Vanilla Syrup", "Half bottle?", "-$19.00"),
            ("Don Julio Blanco", "~30% left?", "-$39.00"),
        ]
        by = cy + 114
        for idx, (name, guess, loss) in enumerate(bottles):
            row_vis = ease_out((t - idx * 0.25) / 0.35)
            if row_vis > 0.05:
                draw_rounded_card(d, (108, by, W - 108, by + 104), radius=20, fill=(32, 26, 22), outline=(52, 42, 34))
                d.text((134, by + 20), name, font=fnt(FONT_BOLD, 28), fill=WHITE)
                d.text((134, by + 58), f"Clipboard note: {guess}", font=fnt(FONT_REG, 22), fill=MUTED)
                d.text((W - 265, by + 34), loss, font=fnt(FONT_MONO, 28), fill=RED_ALERT)
            by += 120

    # SCENE 2: The 45ml vs 60ml Rush Free-Pour Math
    elif t < s2_end:
        lt = t - s1_end
        st = ease_out(lt / 0.45)
        draw_rounded_card(d, (72, 190, 445, 246), radius=18, fill=(55, 20, 20), outline=RED_ALERT, width=2)
        d.text((98, 204), "HIDDEN POUR VARIANCE", font=fnt(FONT_MONO, 21), fill=(254, 202, 202))

        draw_wrapped_text(
            d,
            "15 ML OVER-POUR = $142 GONE BY MONDAY",
            72,
            280,
            fnt(FONT_DISPLAY, 84),
            WHITE,
            W - 144,
            line_spacing=6,
        )

        # Comparison bars
        cy = 500
        draw_rounded_card(d, (72, cy, W - 72, cy + 680), radius=34, fill=(24, 20, 17), outline=(75, 58, 42), width=2)

        # Standard 45ml
        d.text((116, cy + 44), "STANDARD JIGGER POUR", font=fnt(FONT_MONO, 24), fill=GREEN_OK)
        d.text((W - 230, cy + 44), "45 ml", font=fnt(FONT_MONO, 30), fill=WHITE)
        d.rounded_rectangle((116, cy + 96, W - 116, cy + 148), radius=14, fill=(38, 32, 27))
        d.rounded_rectangle((116, cy + 96, 116 + int((W - 232) * 0.62 * st), cy + 148), radius=14, fill=GREEN_OK)

        # Rush 60ml
        d.text((116, cy + 196), "FRIDAY RUSH FREE-POUR", font=fnt(FONT_MONO, 24), fill=RED_ALERT)
        d.text((W - 230, cy + 196), "60 ml", font=fnt(FONT_MONO, 30), fill=RED_ALERT)
        d.rounded_rectangle((116, cy + 248, W - 116, cy + 300), radius=14, fill=(38, 32, 27))
        d.rounded_rectangle((116, cy + 248, 116 + int((W - 232) * 0.88 * st), cy + 300), radius=14, fill=RED_ALERT)

        # Big animated loss counter
        loss_val = int(142 * ease_out(lt / 2.6))
        liters_val = 1.2 * ease_out(lt / 2.6)
        draw_rounded_card(d, (116, cy + 356, W - 116, cy + 628), radius=26, fill=(38, 17, 17), outline=RED_ALERT, width=2)
        d.text((150, cy + 388), "80 WEEKEND COCKTAILS", font=fnt(FONT_MONO, 24), fill=(252, 165, 165))
        d.text((150, cy + 436), f"-${loss_val}", font=fnt(FONT_DISPLAY, 136), fill=RED_ALERT)
        d.text((520, cy + 478), f"({liters_val:.1f}L Spirit Lost)", font=fnt(FONT_BOLD, 34), fill=WHITE)

    # SCENE 3: Realistic BarMX / JIGGER Phone UI Demo
    elif t < s3_end:
        lt = t - s2_end
        st = ease_out(lt / 0.45)
        draw_rounded_card(d, (72, 186, 440, 240), radius=18, fill=(48, 32, 12), outline=AMBER, width=2)
        d.text((98, 200), "BARMX · LIVE INVENTORY", font=fnt(FONT_MONO, 21), fill=AMBER_SOFT)

        # Realistic iPhone frame showing app.html UI
        px1, py1, px2, py2 = 120, 272, W - 120, 1290
        draw_rounded_card(d, (px1 - 10, py1 - 10, px2 + 10, py2 + 10), radius=58, fill=(44, 38, 34), outline=(92, 76, 62), width=3)
        draw_rounded_card(d, (px1, py1, px2, py2), radius=50, fill=(14, 11, 9), outline=(28, 22, 18), width=2)

        # Dynamic island
        d.rounded_rectangle((W // 2 - 95, py1 + 22, W // 2 + 95, py1 + 52), radius=15, fill=(4, 4, 4))

        # App Header inside phone
        d.text((px1 + 42, py1 + 78), "JIGGER", font=fnt(FONT_DISPLAY, 48), fill=AMBER)
        d.text((px1 + 175, py1 + 90), "Shift #42 · Live", font=fnt(FONT_MONO, 22), fill=GREEN_OK)

        # KPI Row inside phone
        draw_rounded_card(d, (px1 + 36, py1 + 148, W // 2 - 12, py1 + 264), radius=20, fill=(24, 20, 16), outline=(56, 44, 34))
        d.text((px1 + 56, py1 + 168), "POUR COST", font=fnt(FONT_MONO, 19), fill=MUTED)
        d.text((px1 + 56, py1 + 202), "19.4%", font=fnt(FONT_BOLD, 40), fill=GREEN_OK)

        draw_rounded_card(d, (W // 2 + 12, py1 + 148, px2 - 36, py1 + 264), radius=20, fill=(24, 20, 16), outline=(56, 44, 34))
        d.text((W // 2 + 32, py1 + 168), "SAVED / MO", font=fnt(FONT_MONO, 19), fill=MUTED)
        d.text((W // 2 + 32, py1 + 202), "$568", font=fnt(FONT_BOLD, 40), fill=AMBER_SOFT)

        # Interactive Bottle Slider Card (animates tap at lt > 1.5)
        tap_prog = ease_out((lt - 1.2) / 1.2)
        level_pct = int(40 + 22 * tap_prog)
        draw_rounded_card(d, (px1 + 36, py1 + 290, px2 - 36, py1 + 506), radius=24, fill=(28, 22, 17), outline=AMBER, width=2)
        d.text((px1 + 60, py1 + 314), "Jameson Irish 700ml", font=fnt(FONT_BOLD, 28), fill=WHITE)
        d.text((px1 + 60, py1 + 354), f"Level: {level_pct}%  ·  $18.40 remaining", font=fnt(FONT_REG, 22), fill=AMBER_SOFT)
        # Slider bar
        d.rounded_rectangle((px1 + 60, py1 + 408, px2 - 60, py1 + 432), radius=12, fill=(46, 36, 28))
        fill_w = int((px2 - px1 - 120) * (level_pct / 100.0))
        d.rounded_rectangle((px1 + 60, py1 + 408, px1 + 60 + fill_w, py1 + 432), radius=12, fill=AMBER)
        # Tap pulse indicator
        if 1.0 < lt < 3.0:
            pulse = 18 + int(8 * math.sin(lt * 10))
            cx_knob = px1 + 60 + fill_w
            cy_knob = py1 + 420
            d.ellipse((cx_knob - pulse, cy_knob - pulse, cx_knob + pulse, cy_knob + pulse), outline=WHITE, width=3)
        d.text((px1 + 60, py1 + 454), "2-sec tap logged · No spreadsheet", font=fnt(FONT_MONO, 19), fill=GREEN_OK)

        # Par Alert Card
        draw_rounded_card(d, (px1 + 36, py1 + 530, px2 - 36, py1 + 690), radius=24, fill=(36, 24, 16), outline=(120, 74, 24))
        d.text((px1 + 60, py1 + 556), "LOW PAR ALERT · GIFFARD CARAMEL", font=fnt(FONT_MONO, 20), fill=AMBER_SOFT)
        d.text((px1 + 60, py1 + 596), "2 bottles left — Reorder before Fri", font=fnt(FONT_BOLD, 24), fill=WHITE)
        d.text((px1 + 60, py1 + 636), "Iced Mocha 400ml recipe locked (2 pumps)", font=fnt(FONT_REG, 20), fill=MUTED)

        # Export Shift Button
        btn_fill = GREEN_OK if lt > 4.2 else AMBER
        btn_txt = "SHIFT HANDOVER CSV EXPORTED ✓" if lt > 4.2 else "EXPORT SHIFT HANDOVER SHEET"
        draw_rounded_card(d, (px1 + 36, py1 + 724, px2 - 36, py1 + 812), radius=22, fill=btn_fill, outline=btn_fill)
        bbox = d.textbbox((0, 0), btn_txt, font=fnt(FONT_BOLD, 24))
        d.text((W // 2 - (bbox[2] - bbox[0]) // 2, py1 + 754), btn_txt, font=fnt(FONT_BOLD, 24), fill=(12, 10, 9))

        # Bottom status inside phone
        d.text((px1 + 60, py1 + 860), "Offline-ready · Works behind any bar", font=fnt(FONT_REG, 22), fill=MUTED)

    # SCENE 4: Strong CTA
    else:
        lt = t - s3_end
        st = ease_out(lt / 0.45)
        draw_rounded_card(d, (72, 260, 445, 316), radius=18, fill=(20, 48, 28), outline=GREEN_OK, width=2)
        d.text((98, 274), "2 MONTHS FREE · ZERO RISK", font=fnt(FONT_MONO, 21), fill=(187, 247, 208))

        draw_wrapped_text(
            d,
            "STOP GUESSING AT 2 A.M.",
            72,
            350,
            fnt(FONT_DISPLAY, 112),
            WHITE,
            W - 144,
            line_spacing=8,
        )

        draw_rounded_card(d, (72, 650, W - 72, 1040), radius=36, fill=(24, 20, 16), outline=AMBER, width=3)
        d.text((120, 700), "START YOUR FREE TRIAL", font=fnt(FONT_MONO, 26), fill=AMBER_SOFT)
        d.text((120, 765), "barmx.pages.dev", font=fnt(FONT_BOLD, 68), fill=WHITE)
        d.text((120, 880), "✓ 60-second setup   ✓ Live pour cost   ✓ Shift CSV", font=fnt(FONT_REG, 27), fill=MUTED)
        draw_rounded_card(d, (120, 945, 510, 1005), radius=18, fill=AMBER, outline=AMBER)
        d.text((152, 960), "LINK IN BIO / DESCRIPTION →", font=fnt(FONT_BOLD, 23), fill=(12, 10, 9))

    # Synchronized Subtitle Pill (Bottom Safe Zone above TikTok/Reels UI)
    active_txt = ""
    for cs, ce, txt in cues:
        if cs <= t <= ce + 0.15:
            active_txt = txt
            break
    if not active_txt and cues:
        # fallback to nearest previous cue
        for cs, ce, txt in cues:
            if t >= cs:
                active_txt = txt

    if active_txt:
        sub_font = fnt(FONT_BOLD, 34)
        # Wrap subtitle nicely
        words = active_txt.split()
        lines = []
        cur = ""
        for w in words:
            test = (cur + " " + w).strip()
            bb = d.textbbox((0, 0), test, font=sub_font)
            if bb[2] - bb[0] <= W - 180:
                cur = test
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        lines = lines[:3]

        box_h = 44 + len(lines) * 48
        box_y1 = 1490 - box_h // 2
        draw_rounded_card(d, (64, box_y1, W - 64, box_y1 + box_h), radius=26, fill=(14, 11, 9), outline=(72, 56, 40), width=2)
        sy = box_y1 + 22
        for ln in lines:
            bb = d.textbbox((0, 0), ln, font=sub_font)
            lw = bb[2] - bb[0]
            d.text((W // 2 - lw // 2, sy), ln, font=sub_font, fill=WHITE)
            sy += 48

    # Subtle bottom watermark
    d.text((W // 2 - 145, 1820), "barmx.pages.dev", font=fnt(FONT_MONO, 26), fill=(120, 110, 100))
    return frame


def send_to_telegram(mp4_path: Path, caption: str):
    token = os.environ.get("TG_TOKEN", "9033477679:AAFsOuvqYwXeR-wLCYmwBVyiooJAty_ym5g")
    chat_id = os.environ.get("TG_CHAT_ID", "8648686094")
    res = subprocess.run(
        [
            "curl",
            "-sS",
            "-X",
            "POST",
            f"https://api.telegram.org/bot{token}/sendVideo",
            "-F",
            f"chat_id={chat_id}",
            "-F",
            f"video=@{mp4_path}",
            "-F",
            f"caption={caption}",
            "-F",
            "supports_streaming=true",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    print("Telegram response:", res.stdout[:300])


def main():
    audio_path, duration, cues = build_audio_and_cues()
    total_dur = duration + 0.6
    total_frames = int(math.ceil(total_dur * FPS))
    print(f"Rendering {total_frames} frames ({total_dur:.2f}s) at {W}x{H} {FPS}fps...")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-s",
        f"{W}x{H}",
        "-pix_fmt",
        "rgb24",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-i",
        str(audio_path),
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        "-shortest",
        str(OUT_MP4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    for i in range(total_frames):
        t = i / FPS
        img = render_frame(t, total_dur, cues)
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    stderr = proc.stderr.read().decode("utf-8", errors="ignore")
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg failed ({ret}): {stderr[-600:]}")

    size_mb = OUT_MP4.stat().st_size / (1024 * 1024)
    print(f"Video generated: {OUT_MP4} ({size_mb:.2f} MB)")

    caption = (
        "🎬 BarMX JIGGER — Reel #1 (جاهز للنشر مباشرة)\n"
        "📌 القصة: ليلة الجمعة الساعة 2 صباحاً — خسارة $142 من السكب العشوائي\n"
        "📱 المقاس: 1080x1920 (YouTube Shorts / IG Reels / TikTok / FB Reels)\n\n"
        "📝 Caption جاهز للنسخ:\n"
        "2:00 AM after a 12-hour shift is the worst time to eyeball 18 open bottles. "
        "A 15ml free-pour drift across 80 weekend cocktails = $142 gone before Monday.\n"
        "Log your shift in 30 seconds at barmx.pages.dev (2 months free)."
    )
    send_to_telegram(OUT_MP4, caption)


if __name__ == "__main__":
    main()
