#!/usr/bin/env python3
"""
Shared QA Guard for all 17 agents (Anti-AI-Mistake Gate).
Checks Arabic RTL rendering safety, banned AI phrases, ffprobe streams, audio volume, and frame variance.
"""
import json, re, subprocess
from pathlib import Path
from PIL import Image, ImageStat, features

BANNED_AI_PHRASES = [
    "دعونا نغوص", "في خضم", "في نهاية المطاف", "تجدر الإشارة",
    "رحلة عبر الزمن", "تُنسج خيوط", "عالمٍ يتسارع", "عالم يتسارع",
    "لا يمكن إنكار", "بلا شك", "في هذا السياق", "يُعدّ هذا",
]


def check_arabic_text_qa(text: str) -> list[str]:
    issues = []
    if not text or len(text.strip()) < 10:
        issues.append("Arabic text is empty or too short")
    for p in BANNED_AI_PHRASES:
        if p in text:
            issues.append(f"Banned AI cliché detected: {p}")
    # Prevent double-BiDi bug: presentation forms U+FE70..U+FEFF should never be stored in logical text when raqm=True
    if features.check("raqm") and re.search(r"[\uFE70-\uFEFF]", text):
        issues.append("Arabic presentation forms detected while Pillow raqm=True (risk of double-BiDi reversal)")
    return issues


def verify_video_qa(mp4: Path, expected_w: int, expected_h: int, min_dur: float = 15.0) -> str:
    if not mp4.exists() or mp4.stat().st_size < 350_000:
        raise RuntimeError(f"QA FAILED: MP4 missing or too small ({mp4.stat().st_size if mp4.exists() else 0} bytes)")
    probe = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height", "-show_entries", "format=duration", "-of", "json", str(mp4)],
        capture_output=True, text=True, check=True,
    ).stdout)
    streams = probe.get("streams", [])
    v_streams = [s for s in streams if s.get("codec_type") == "video"]
    a_streams = [s for s in streams if s.get("codec_type") == "audio"]
    dur = float(probe["format"]["duration"])
    if not v_streams or not a_streams:
        raise RuntimeError("QA FAILED: Missing video or audio stream")
    if v_streams[0].get("width") != expected_w or v_streams[0].get("height") != expected_h:
        raise RuntimeError(f"QA FAILED: Resolution {v_streams[0].get('width')}x{v_streams[0].get('height')} != {expected_w}x{expected_h}")
    if dur < min_dur:
        raise RuntimeError(f"QA FAILED: Duration {dur:.1f}s < {min_dur}s")

    vol = subprocess.run(["ffmpeg", "-i", str(mp4), "-t", "60", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    m_mean = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", vol)
    if not m_mean or float(m_mean.group(1)) < -45.0:
        raise RuntimeError(f"QA FAILED: Audio silent or too quiet ({m_mean.group(1) if m_mean else 'N/A'} dB)")

    frame_check = mp4.parent / "qa_guard_frame.png"
    subprocess.run(["ffmpeg", "-y", "-ss", f"{min(5.0, dur/2):.1f}", "-i", str(mp4), "-vframes", "1", str(frame_check)], capture_output=True, check=True)
    if max(ImageStat.Stat(Image.open(frame_check).convert("RGB")).stddev) < 4.0:
        raise RuntimeError("QA FAILED: Blank or solid-color frame detected")
    return f"{expected_w}x{expected_h}, dur={dur:.1f}s, mean_vol={m_mean.group(1)} dB, size={mp4.stat().st_size//1024} KB"
