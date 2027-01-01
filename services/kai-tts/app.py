import base64
import io
import os
import re
from typing import Optional

import edge_tts
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Kai Neural Levantine TTS", version="1.2")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

API_KEY = os.environ.get("TTS_API_KEY", "").strip()
DEFAULT_VOICE = os.environ.get("DEFAULT_VOICE", "ar-LB-RamiNeural").strip()
ALLOWED_VOICES = {
    "ar-LB-RamiNeural",
    "ar-LB-LaylaNeural",
    "ar-SY-LaithNeural",
    "ar-SY-AmanyNeural",
    "ar-JO-TaimNeural",
    "ar-JO-SanaNeural",
    "ar-EG-ShakirNeural",
}
MOODS = {
    "calm": ("-3%", "-1Hz"),
    "friendly": ("+2%", "+2Hz"),
    "focused": ("+4%", "-2Hz"),
    "excited": ("+7%", "+4Hz"),
    "soft": ("-6%", "-2Hz"),
}


class TTSReq(BaseModel):
    text: str
    voice: Optional[str] = None
    mood: Optional[str] = "calm"
    rate: Optional[str] = None
    pitch: Optional[str] = None


def clean_for_speech(raw: str) -> str:
    t = re.sub(r"```[\s\S]*?```", " ", raw or "")
    t = re.sub(r"[`*_#>|]+", " ", t)
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    # Keep essential spoken core (first 1-2 sentences, max ~220 chars)
    parts = re.split(r"(?<=[.!؟،])\s+", t)
    out = ""
    for p in parts:
        if len(out) + len(p) + 1 <= 220:
            out = (out + " " + p).strip()
        else:
            break
    return (out or t[:220]).strip()


@app.get("/health")
def health():
    return {
        "ok": True,
        "service": "kai-tts",
        "version": "1.2",
        "default_voice": DEFAULT_VOICE,
        "moods": sorted(MOODS.keys()),
        "voices": sorted(ALLOWED_VOICES),
    }


@app.post("/tts")
async def tts(req: TTSReq, x_tts_key: Optional[str] = Header(default=None)):
    if API_KEY and x_tts_key != API_KEY:
        raise HTTPException(status_code=401, detail="Unauthorized")
    text = clean_for_speech(req.text)
    if not text:
        raise HTTPException(status_code=400, detail="Empty text")
    voice = req.voice if req.voice in ALLOWED_VOICES else DEFAULT_VOICE
    m_rate, m_pitch = MOODS.get((req.mood or "calm").lower(), MOODS["calm"])
    rate = req.rate if req.rate and re.match(r"^[+-]\d{1,2}%$", req.rate) else m_rate
    pitch = req.pitch if req.pitch and re.match(r"^[+-]\d{1,2}Hz$", req.pitch) else m_pitch
    try:
        comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
        buf = io.BytesIO()
        async for chunk in comm.stream():
            if chunk.get("type") == "audio":
                buf.write(chunk["data"])
        audio_bytes = buf.getvalue()
        if not audio_bytes:
            raise HTTPException(status_code=502, detail="Empty audio stream")
        return {
            "ok": True,
            "voice": voice,
            "mood": (req.mood or "calm").lower(),
            "mime": "audio/mpeg",
            "spoken_text": text,
            "audio_b64": base64.b64encode(audio_bytes).decode("ascii"),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e)[:120])
