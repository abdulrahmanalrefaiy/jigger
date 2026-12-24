#!/usr/bin/env python3
"""Lightweight CPU-friendly Kokoro-82M ONNX TTS helper for English channels."""
import os, subprocess
from pathlib import Path

_KOKORO = None

def _get_kokoro():
    global _KOKORO
    if _KOKORO is not None:
        return _KOKORO
    base = Path(os.environ.get("KOKORO_MODEL_DIR", ".cache/kokoro"))
    model = base / "kokoro-v1.0.onnx"
    voices = base / "voices-v1.0.bin"
    if not model.exists() or not voices.exists():
        print(f"[kokoro] model files missing in {base}; falling back to edge-tts")
        return None
    from kokoro_onnx import Kokoro
    _KOKORO = Kokoro(str(model), str(voices))
    return _KOKORO

def try_kokoro_voice(text: str, out_mp3, voice: str = "am_michael", speed: float = 1.0) -> bool:
    try:
        import soundfile as sf
        from thumb_and_audio_utils import sanitize_tts_text
        kokoro = _get_kokoro()
        if kokoro is None:
            return False
        clean = sanitize_tts_text(text, is_arabic=False).strip()
        if not clean:
            return False
        samples, sr = kokoro.create(clean, voice=voice, speed=speed, lang="en-us")
        out_p = Path(out_mp3)
        wav_p = out_p.with_suffix(".kokoro.wav")
        sf.write(str(wav_p), samples, sr)
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(wav_p), "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k", str(out_p)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        if wav_p.exists():
            wav_p.unlink()
        if out_p.exists() and out_p.stat().st_size > 1000:
            print(f"[kokoro] OK voice={voice} bytes={out_p.stat().st_size}")
            return True
    except Exception as e:
        print(f"[kokoro] skipped ({type(e).__name__}: {e})")
    return False
