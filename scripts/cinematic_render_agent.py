#!/usr/bin/env python3
"""Heavyweight $0 Full HD Cinematic Render Agent (FFmpeg CPU)."""
import subprocess
from pathlib import Path

CHANNEL_GRADES = {
    "athar": "eq=contrast=1.08:brightness=-0.01:saturation=1.10,colorbalance=rs=0.04:gs=0.01:bs=-0.04,vignette=PI/5",
    "barmx": "eq=contrast=1.12:brightness=-0.02:saturation=1.05,colorbalance=rs=-0.02:gs=0.02:bs=0.01,vignette=PI/5.5",
    "gaming": "eq=contrast=1.14:brightness=0.00:saturation=1.22,colorbalance=rs=-0.02:gs=0.01:bs=0.04,vignette=PI/6",
}

def probe_duration(media_path: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(media_path),
    ], text=True).strip()
    return max(1.0, float(out))

def _ken_burns_expr(scene_idx: int, frames: int, w: int, h: int) -> str:
    mode, f = scene_idx % 4, max(1, frames)
    if mode == 0:
        return f"zoompan=z='min(1.0+0.12*on/{f},1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={f}:s={w}x{h}:fps=30"
    if mode == 1:
        return f"zoompan=z='max(1.12-0.12*on/{f},1.0)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={f}:s={w}x{h}:fps=30"
    if mode == 2:
        return f"zoompan=z='1.10':x='(iw-iw/zoom)*(on/{f})':y='ih/2-(ih/zoom/2)':d={f}:s={w}x{h}:fps=30"
    return f"zoompan=z='1.10':x='(iw-iw/zoom)*(1-on/{f})':y='ih/2-(ih/zoom/2)':d={f}:s={w}x{h}:fps=30"

def render_cinematic_scene(
    image_path: Path, audio_path: Path, out_mp4: Path,
    channel: str = "athar", scene_idx: int = 0, portrait: bool = False,
    fade_sec: float = 0.28, crf: int = 18, preset: str = "medium",
) -> Path:
    w, h = (1080, 1920) if portrait else (1920, 1080)
    dur = probe_duration(audio_path)
    frames = max(30, int(round(dur * 30)))
    kb = _ken_burns_expr(scene_idx, frames, w, h)
    grade = CHANNEL_GRADES.get(channel, CHANNEL_GRADES["athar"])
    _ss = 2 if w < 2560 else 1.5
    pre_w, pre_h = (int(w * _ss), int(h * _ss))
    fade_out_st = max(0.0, dur - fade_sec)
    vf = (
        f"scale={pre_w}:{pre_h}:force_original_aspect_ratio=increase,"
        f"crop={pre_w}:{pre_h},{kb},unsharp=5:5:0.45:5:5:0.0,{grade},"
        f"fade=t=in:st=0:d={fade_sec:.2f},fade=t=out:st={fade_out_st:.2f}:d={fade_sec:.2f},format=yuv420p"
    )
    af = "highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-i", str(image_path), "-i", str(audio_path),
        "-vf", vf, "-af", af, "-t", f"{dur:.3f}", "-r", "30",
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(out_mp4),
    ], check=True)
    return out_mp4
