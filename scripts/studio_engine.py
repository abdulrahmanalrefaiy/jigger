"""Shared BarMX / Athar / Refaiy Gaming Studio Engine."""
from __future__ import annotations
import base64, json, os, subprocess, time, urllib.parse, urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (compatible; BarMX-Studio/1.0)"
GEMINI_VOICE_MAP = {"athar_story": "Charon", "athar_short": "Charon", "barmx": "Orus", "gaming": "Puck"}
GEMINI_STYLE_MAP = {
    "athar_story": "Read softly in warm, calm Arabic like a gentle bedtime storyteller with natural pauses and breathing:",
    "athar_short": "Read warmly and intimately in clear modern Arabic like a compelling short-film narrator:",
    "barmx": "Read crisply in a confident, modern hospitality founder voice with clean pacing:",
    "gaming": "Read with upbeat, engaging energy like a top English gaming Shorts creator:",
}
ELEVEN_VOICE_MAP = {"athar_story": "JBFqnCBsd6RMkjVDRZzb", "athar_short": "JBFqnCBsd6RMkjVDRZzb", "barmx": "pNInz6obpgDQGcFmaJgB", "gaming": "ErXwobaYiN019PkySvjV"}

def try_elevenlabs_tts(text: str, out_mp3: Path, channel: str = "athar_short") -> bool:
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not key or not text.strip(): return False
    vid = os.environ.get("ELEVENLABS_VOICE_ID", "").strip() or ELEVEN_VOICE_MAP.get(channel, "JBFqnCBsd6RMkjVDRZzb")
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=mp3_44100_128"
    payload = {"text": text.strip(), "model_id": "eleven_multilingual_v2", "voice_settings": {"stability": 0.45, "similarity_boost": 0.78, "style": 0.35, "use_speaker_boost": True}}
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST", headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg", "User-Agent": UA})
        with urllib.request.urlopen(req, timeout=45) as r: audio = r.read()
        if len(audio) < 4000: return False
        Path(out_mp3).write_bytes(audio)
        print(f"[Studio] ElevenLabs OK ({channel}, {len(audio)} bytes)")
        return True
    except Exception as e:
        print(f"[Studio] ElevenLabs skipped: {e}")
        return False

def try_gemini_tts(text: str, out_mp3: Path, channel: str = "athar_short") -> bool:
    key = os.environ.get("GEMINI_API_KEY", "").strip() or os.environ.get("GOOGLE_API_KEY", "").strip()
    if not key or not text.strip(): return False
    vname = GEMINI_VOICE_MAP.get(channel, "Charon")
    prompt = f"{GEMINI_STYLE_MAP.get(channel, '')}\n{text.strip()}"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent?key={urllib.parse.quote(key)}"
    payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": vname}}}}}
    for _try in range(3):
      try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST", headers={"Content-Type": "application/json", "User-Agent": UA})
        with urllib.request.urlopen(req, timeout=55) as r: data = json.loads(r.read().decode("utf-8"))
        pcm = base64.b64decode(data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
        if len(pcm) < 4000: return False
        out_p = Path(out_mp3); raw = out_p.with_suffix(".pcm"); raw.write_bytes(pcm)
        subprocess.run(["ffmpeg", "-y", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(raw), "-c:a", "libmp3lame", "-b:a", "192k", str(out_p)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        raw.unlink(missing_ok=True)
        print(f"[Studio] Gemini TTS OK ({channel}/{vname})")
        return out_p.exists() and out_p.stat().st_size > 3000
      except Exception as e:
        global _GEMINI_TTS_DISABLED
        if "429" in str(e):
            if _try < 2:
                wait = 15 + 20 * _try
                print(f"[Studio] Gemini TTS 429 — backing off {wait}s then retrying ({_try + 1}/3)")
                time.sleep(wait)
                continue
            _GEMINI_TTS_DISABLED = True
            print("[Studio] Gemini TTS 429 three times — switching to free edge-tts for rest of run")
        else:
            print(f"[Studio] Gemini TTS skipped: {e}")
        return False

_GEMINI_TTS_DISABLED = False

def try_studio_voice(text: str, out_mp3: Path, channel: str = "athar_short") -> str | None:
    global _GEMINI_TTS_DISABLED
    if os.environ.get("ENABLE_ELEVENLABS", "").strip() == "1":
        if try_elevenlabs_tts(text, out_mp3, channel): return "elevenlabs"
    if not _GEMINI_TTS_DISABLED:
        if try_gemini_tts(text, out_mp3, channel): return "gemini_tts"
    return None

def fetch_pexels_broll(query: str, out_mp4: Path, idx: int = 0, orientation: str = "portrait", min_w: int = 720) -> bool:
    key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not key: return False
    out_p = Path(out_mp4)
    if out_p.exists() and out_p.stat().st_size > 120_000: return True
    try:
        req = urllib.request.Request(f"https://api.pexels.com/videos/search?query={urllib.parse.quote(query)}&orientation={orientation}&per_page=8", headers={"Authorization": key, "User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r: videos = json.loads(r.read().decode("utf-8")).get("videos") or []
        if not videos: return False
        mp4s = [f for f in (videos[idx % len(videos)].get("video_files") or []) if f.get("file_type") == "video/mp4" and int(f.get("width") or 0) >= min_w]
        if not mp4s: return False
        mp4s.sort(key=lambda f: abs(int(f.get("width") or 0) - 1080))
        with urllib.request.urlopen(urllib.request.Request(mp4s[0]["link"], headers={"User-Agent": UA}), timeout=45) as vr: data = vr.read()
        if len(data) < 120_000: return False
        out_p.write_bytes(data); print(f"[Studio] Pexels OK ({query})"); return True
    except Exception as e:
        print(f"[Studio] Pexels skipped: {e}"); return False

def fetch_pixabay_broll(query: str, out_mp4: Path, idx: int = 0, min_w: int = 720) -> bool:
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key: return False
    out_p = Path(out_mp4)
    if out_p.exists() and out_p.stat().st_size > 120_000: return True
    try:
        req = urllib.request.Request(f"https://pixabay.com/api/videos/?key={urllib.parse.quote(key)}&q={urllib.parse.quote(query)}&per_page=8&safesearch=true", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r: hits = json.loads(r.read().decode("utf-8")).get("hits") or []
        if not hits: return False
        pick = hits[idx % len(hits)].get("videos") or {}
        vurl = next(((pick.get(t) or {}).get("url") for t in ("large", "medium", "small") if (pick.get(t) or {}).get("url") and int((pick.get(t) or {}).get("width") or 0) >= min_w), "")
        if not vurl: return False
        with urllib.request.urlopen(urllib.request.Request(vurl, headers={"User-Agent": UA}), timeout=45) as vr: data = vr.read()
        if len(data) < 120_000: return False
        out_p.write_bytes(data); print(f"[Studio] Pixabay OK ({query})"); return True
    except Exception as e:
        print(f"[Studio] Pixabay skipped: {e}"); return False

def fetch_studio_broll(query: str, out_mp4: Path, idx: int = 0, orientation: str = "portrait", min_w: int = 720) -> bool:
    return fetch_pexels_broll(query, out_mp4, idx=idx, orientation=orientation, min_w=min_w) or fetch_pixabay_broll(query, out_mp4, idx=idx, min_w=min_w)

def fetch_freesound_ambient_wav(query: str, out_wav: Path, max_dur: float = 45.0) -> bool:
    key = os.environ.get("FREESOUND_API_KEY", "").strip()
    if not key: return False
    try:
        url = f"https://freesound.org/apiv2/search/text/?query={urllib.parse.quote(query)}&fields=id,name,previews,duration&filter=duration:[12 TO 180]&page_size=5&token={urllib.parse.quote(key)}"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=20) as r: results = json.loads(r.read().decode("utf-8")).get("results") or []
        for item in results:
            prev = (item.get("previews") or {}).get("preview-hq-mp3") or ""
            if not prev: continue
            tmp = Path(out_wav).with_suffix(".fs.mp3")
            with urllib.request.urlopen(urllib.request.Request(prev, headers={"User-Agent": UA}), timeout=30) as pr: tmp.write_bytes(pr.read())
            subprocess.run(["ffmpeg", "-y", "-i", str(tmp), "-t", f"{max_dur:.1f}", "-ar", "44100", "-ac", "2", str(out_wav)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            tmp.unlink(missing_ok=True)
            if Path(out_wav).exists() and Path(out_wav).stat().st_size > 50_000:
                print(f"[Studio] Freesound OK ({query})"); return True
        return False
    except Exception as e:
        print(f"[Studio] Freesound skipped: {e}"); return False
