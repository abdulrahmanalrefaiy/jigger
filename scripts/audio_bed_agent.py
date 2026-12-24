#!/usr/bin/env python3
"""$0 Procedural Ambient Bed & Auto-Ducking Agent (100% copyright-free FFmpeg synthesis).
Generates channel-matched atmospheric beds and mixes them under voiceover using sidechaincompress.
"""
import subprocess
from pathlib import Path

def _bed_filter(channel: str) -> str:
    if channel == "athar":
        # Warm indigo night air + soft deep drone
        return "aevalsrc=0.035*sin(2*PI*55*t)+0.025*sin(2*PI*82.4*t)+0.015*sin(2*PI*110*t):s=48000,lowpass=f=220"
    if channel == "barmx":
        # Subtle warm lounge sub bed
        return "aevalsrc=0.028*sin(2*PI*65.4*t)+0.02*sin(2*PI*98*t):s=48000,lowpass=f=260"
    # Gaming: atmospheric neon synth pulse
    return "aevalsrc=0.03*sin(2*PI*49*t)*(0.7+0.3*sin(2*PI*0.25*t))+0.018*sin(2*PI*98*t):s=48000,lowpass=f=320"

def _probe_dur(path: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ], text=True).strip()
    return max(1.0, float(out))

def mix_voice_with_ambient_bed(
    voice_path: Path,
    out_wav: Path,
    channel: str = "athar",
    bed_gain: float = 0.22,
) -> Path:
    try:
        from studio_config import is_addon_enabled, get_ambient_gain
        if not is_addon_enabled('ambient_audio_bed', True):
            return Path(voice_path)
        bed_gain = get_ambient_gain(channel, bed_gain)
    except Exception:
        pass
    dur = _probe_dur(voice_path)
    bed_src = _bed_filter(channel)
    fade_out = max(0.0, dur - 1.2)
    fc = (
        f"{bed_src},atrim=0:{dur:.3f},volume={bed_gain:.2f},"
        f"afade=t=in:st=0:d=1.0,afade=t=out:st={fade_out:.3f}:d=1.2[bed];"
        f"[0:a]aresample=48000,asplit=2[vo_sc][vo_mix];"
        f"[bed][vo_sc]sidechaincompress=threshold=0.03:ratio=5:attack=40:release=350[bed_duck];"
        f"[vo_mix][bed_duck]amix=inputs=2:duration=first:normalize=0,"
        f"highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=11[out]"
    )
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(voice_path),
        "-filter_complex", fc,
        "-map", "[out]",
        "-c:a", "pcm_s16le", "-ar", "48000",
        str(out_wav),
    ]
    subprocess.run(cmd, check=True)
    return out_wav

if __name__ == "__main__":
    print("[audio_bed_agent] ready for channels: athar, barmx, gaming")
