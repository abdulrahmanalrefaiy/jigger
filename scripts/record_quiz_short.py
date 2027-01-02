#!/usr/bin/env python3
"""Generates a Full HD 1080x1920 Daily Gaming IQ Quiz Short from data/daily_quiz_short.json
with English neural VO, 3-second countdown, answer reveal, and 120 BPM copyright-free synthwave beat."""
import asyncio, json, shutil, subprocess
from pathlib import Path

def find_font() -> str:
    for c in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ):
        if Path(c).exists():
            return c
    return ""

def get_duration(path: Path) -> float:
    return float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ], text=True).strip())

async def make_vo(text: str, out_mp3: Path):
    import edge_tts
    await edge_tts.Communicate(text, "en-US-BrianMultilingualNeural", rate="+5%", pitch="+0Hz").save(str(out_mp3))

def build_synthwave(duration: float, out_wav: Path):
    dur = f"{duration + 1.5:.2f}"
    expr = (
        "0.28*sin(2*PI*(55+60*exp(-18*mod(t,0.5)))*t)*exp(-7*mod(t,0.5))"
        "+0.16*sin(2*PI*if(lt(mod(t,4),2),55,if(lt(mod(t,4),3),65.41,73.42))*t)*(0.55+0.45*sin(2*PI*4*t))"
        "+0.09*sin(2*PI*if(lt(mod(t,1),0.25),220,if(lt(mod(t,1),0.5),261.63,if(lt(mod(t,1),0.75),329.63,392.0)))*t)*exp(-5*mod(t,0.25))"
    )
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d={dur}",
        "-af", "lowpass=f=2400,highpass=f=42,volume=0.42",
        str(out_wav),
    ], check=True)

def render_card(q: str, opts: list[str], ans: str, reveal: bool, countdown_txt: str, out_png: Path):
    from PIL import Image, ImageDraw, ImageFont
    W, H = 1080, 1920
    img = Image.new("RGB", (W, H), (8, 12, 24))
    d = ImageDraw.Draw(img)
    # Subtle neon grid backdrop
    for y in range(0, H, 80):
        d.line([(0, y), (W, y)], fill=(18, 30, 52), width=2)
    for x in range(0, W, 80):
        d.line([(x, 0), (x, H)], fill=(18, 30, 52), width=2)
    d.rectangle([0, 0, W, 18], fill=(0, 229, 255))
    d.rectangle([0, H - 18, W, H], fill=(255, 46, 147))

    fp = find_font()
    f_badge = ImageFont.truetype(fp, 44) if fp else ImageFont.load_default()
    f_q = ImageFont.truetype(fp, 62) if fp else ImageFont.load_default()
    f_opt = ImageFont.truetype(fp, 48) if fp else ImageFont.load_default()
    f_cd = ImageFont.truetype(fp, 92) if fp else ImageFont.load_default()
    f_cta = ImageFont.truetype(fp, 44) if fp else ImageFont.load_default()

    # Top badge
    d.rounded_rectangle([180, 140, 900, 235], radius=24, fill=(0, 60, 80), outline=(0, 229, 255), width=4)
    d.text((W // 2, 188), "GAMING IQ QUIZ", fill=(124, 255, 220), font=f_badge, anchor="mm")

    # Word-wrap question
    words, lines, cur = q.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if len(test) > 22:
            lines.append(cur); cur = w
        else:
            cur = test
    if cur:
        lines.append(cur)
    qy = 430
    for ln in lines[:4]:
        d.text((W // 2, qy), ln, fill=(255, 255, 255), font=f_q, anchor="mm")
        qy += 86

    # Options A-D
    labels = ["A", "B", "C", "D"]
    oy = 820
    for i, opt in enumerate(opts[:4]):
        is_ans = reveal and opt.strip().lower() == ans.strip().lower()
        bg = (14, 92, 58) if is_ans else (18, 26, 46)
        bd = (52, 211, 153) if is_ans else (0, 229, 255)
        d.rounded_rectangle([90, oy, 990, oy + 125], radius=22, fill=bg, outline=bd, width=4)
        txt = f"{labels[i]}.  {opt}"
        d.text((135, oy + 62), txt, fill=(255, 255, 255), font=f_opt, anchor="lm")
        if is_ans:
            d.text((940, oy + 62), "✓", fill=(110, 231, 183), font=f_opt, anchor="rm")
        oy += 160

    # Countdown or Answer Reveal pill
    pill_col = (52, 211, 153) if reveal else (255, 46, 147)
    d.text((W // 2, 1555), countdown_txt, fill=pill_col, font=f_cd, anchor="mm")

    # Footer CTA
    d.rounded_rectangle([110, 1680, 970, 1785], radius=22, fill=(38, 14, 52), outline=(255, 46, 147), width=4)
    d.text((W // 2, 1732), "PLAY ALL 10 FREE • LINK BELOW", fill=(255, 255, 255), font=f_cta, anchor="mm")
    img.save(out_png)

def main():
    out = Path("public/gameplay")
    out.mkdir(parents=True, exist_ok=True)
    data = json.loads(Path("data/daily_quiz_short.json").read_text(encoding="utf-8"))
    q = data["question"]
    opts = data["options"]
    ans = data["answer"]

    vo_text = (
        f"Only one percent of gamers get this right! {q} "
        f"A: {opts[0]}. B: {opts[1]}. C: {opts[2]}. D: {opts[3]}. "
        f"Three... two... one... The right answer is {ans}! "
        f"Can you score ten out of ten? Play today's full quiz free at the link below."
    )
    vo_mp3 = out / "quiz_vo.mp3"
    music_wav = out / "quiz_music.wav"
    asyncio.run(make_vo(vo_text, vo_mp3))
    vo_dur = get_duration(vo_mp3)
    target_dur = max(16.0, vo_dur + 1.0)
    build_synthwave(target_dur, music_wav)

    c_q = out / "quiz_q.png"
    c_3 = out / "quiz_3.png"
    c_2 = out / "quiz_2.png"
    c_1 = out / "quiz_1.png"
    c_a = out / "quiz_a.png"
    render_card(q, opts, ans, False, "?", c_q)
    render_card(q, opts, ans, False, "3", c_3)
    render_card(q, opts, ans, False, "2", c_2)
    render_card(q, opts, ans, False, "1", c_1)
    render_card(q, opts, ans, True, "ANSWER!", c_a)

    # Timings matched to voiceover length
    t_q = max(5.0, target_dur - 8.5)
    t_ans = 5.5
    concat = out / "quiz_concat.txt"
    concat.write_text(
        f"file '{c_q.name}'\nduration {t_q:.2f}\n"
        f"file '{c_3.name}'\nduration 1.0\n"
        f"file '{c_2.name}'\nduration 1.0\n"
        f"file '{c_1.name}'\nduration 1.0\n"
        f"file '{c_a.name}'\nduration {t_ans:.2f}\n"
        f"file '{c_a.name}'\n",
        encoding="utf-8",
    )
    final_mp4 = out / "quiz_short.mp4"
    fade_start = max(1.0, target_dur - 1.2)
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat),
        "-i", str(vo_mp3), "-i", str(music_wav),
        "-filter_complex",
        f"[0:v]fps=30,format=yuv420p[v];"
        f"[1:a]aresample=48000,highpass=f=70,acompressor=threshold=-18dB:ratio=3:makeup=3.5[vo];"
        f"[2:a]volume=0.18,afade=t=out:st={fade_start:.2f}:d=1.2[bg];"
        f"[vo][bg]amix=inputs=2:duration=first,alimiter=limit=0.92[a]",
        "-map", "[v]", "-map", "[a]", "-t", f"{target_dur:.2f}",
        "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "48000", "-b:a", "192k", "-movflags", "+faststart",
        str(final_mp4),
    ], check=True)
    print(f"QUIZ_FULLHD_MP4: {final_mp4} ({final_mp4.stat().st_size} bytes, dur={target_dur:.2f}s, q={q})")

if __name__ == "__main__":
    main()
