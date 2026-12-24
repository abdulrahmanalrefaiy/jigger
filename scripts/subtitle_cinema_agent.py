#!/usr/bin/env python3
"""Broadcast-grade Cinema Subtitle Agent (.ass generator + FFmpeg burn-in).
Supports Arabic RTL and English, Shorts (1080x1920) and Full HD landscape (1920x1080).
"""
import re, subprocess
from pathlib import Path

# ASS colors are &H00BBGGRR
CHANNEL_STYLES = {
    "athar":  {"font": "Noto Sans Arabic", "primary": "&H00FFFFFF", "accent": "&H00A0E0F8"},
    "barmx":  {"font": "DejaVu Sans",      "primary": "&H00FFFFFF", "accent": "&H0080D840"},
    "gaming": {"font": "DejaVu Sans",      "primary": "&H00FFFFFF", "accent": "&H00FFEB50"},
}

def _fmt_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"

def _chunk_text(text: str, max_words: int) -> list:
    words = [w for w in re.split(r"\s+", (text or "").strip()) if w]
    return [" ".join(words[i:i + max_words]) for i in range(0, len(words), max_words)] or []

def build_ass_subtitles(
    text: str,
    total_duration: float,
    out_ass: Path,
    channel: str = "athar",
    portrait: bool = False,
) -> Path:
    w, h = (1080, 1920) if portrait else (1920, 1080)
    st = CHANNEL_STYLES.get(channel, CHANNEL_STYLES["athar"])
    max_words = 4 if portrait else 7
    font_size = 64 if portrait else 48
    margin_v = 240 if portrait else 72
    chunks = _chunk_text(text, max_words=max_words)
    if not chunks:
        chunks = [""]

    weights = [max(1, len(c)) for c in chunks]
    w_sum = float(sum(weights))
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {w}\n"
        f"PlayResY: {h}\n"
        "WrapStyle: 0\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,"
        "Alignment,MarginL,MarginR,MarginV,Encoding\n"
        f"Style: Default,{st['font']},{font_size},{st['primary']},{st['accent']},&H00000000,&H80000000,"
        f"-1,0,0,0,100,100,0,0,1,4,2,2,60,60,{margin_v},1\n\n"
        "[Events]\n"
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
    )

    cur = 0.0
    events = []
    for idx, ch in enumerate(chunks):
        dur = total_duration * (weights[idx] / w_sum)
        start, end = cur, min(total_duration, cur + dur)
        cur = end
        safe = ch.replace("{", "(").replace("}", ")")
        events.append(f"Dialogue: 0,{_fmt_ass_time(start)},{_fmt_ass_time(end)},Default,,0,0,0,,{safe}")

    out_ass = Path(out_ass)
    out_ass.parent.mkdir(parents=True, exist_ok=True)
    out_ass.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass

def burn_subtitles_ass(video_in: Path, ass_path: Path, video_out: Path, crf: int = 18) -> Path:
    esc = str(ass_path).replace("\\", "/").replace(":", "\\:")
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video_in),
        "-vf", f"ass='{esc}'",
        "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-movflags", "+faststart",
        str(video_out),
    ]
    subprocess.run(cmd, check=True)
    return Path(video_out)

if __name__ == "__main__":
    p = build_ass_subtitles("Why modern game AI secretly lies to make fights feel fair and exciting.", 6.0, Path(__import__("tempfile").gettempdir()) / "test_sub.ass", channel="gaming", portrait=True)
    print(f"[subtitle_cinema_agent] OK -> {p} ({p.stat().st_size} bytes)")
