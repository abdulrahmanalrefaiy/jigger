import base64
import io
import os
import re
from typing import Optional

import edge_tts
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Kai Neural Levantine TTS", version="1.0")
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


class TTSReq(BaseModel):
    text: str
    voice: Optional[str] = None
    rate: Optional[str] = "+0%"


def clean_text(raw: str) -> str:
    t = re.sub(r"[`*_#]+", " ", raw or "")
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:500]


@app.get("/health")
def health():
    return {"ok": True, "service": "kai-tts", "default_voice": DEFAULT_VOICE, "voices": sorted(ALLOWED_VOICES)}


@app.post("/tts")
async def tts(req: TTSReq, x_tts_key: Optional[str] = Header(default=None)):
    if API_KEY and x_tts_key != API_KEY:
        raise HTTPException(status_code=401, detail="Unauthorized")
    text = clean_text(req.text)
    if not text:
        raise HTTPException(status_code=400, detail="Empty text")
    voice = req.voice if req.voice in ALLOWED_VOICES else DEFAULT_VOICE
    rate = req.rate if req.rate and re.match(r"^[+-]\d{1,2}%$", req.rate) else "+0%"
    try:
        comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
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
            "mime": "audio/mpeg",
            "audio_b64": base64.b64encode(audio_bytes).decode("ascii"),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e)[:120])
