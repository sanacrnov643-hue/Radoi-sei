from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field
import edge_tts
import asyncio
import re

app = FastAPI(title="RadioTTS Edge TTS Backend", version="1.0.0")

# The Android WebView calls this API. For a public deployment, restrict origins
# to your app's trusted web origin if you later add one.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2400)
    voice: str = Field(min_length=3, max_length=100)
    rate: str = Field(default="+0%", pattern=r"^[+-](?:[0-9]|[1-9][0-9])%$")
    pitch: str = Field(default="+0Hz", pattern=r"^[+-](?:[0-9]|[1-9][0-9]|[1-4][0-9][0-9])Hz$")

@app.get("/")
async def root():
    return {"service": "RadioTTS Edge TTS Backend", "status": "ok"}

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/voices")
async def voices():
    try:
        items = await edge_tts.list_voices()
        return [
            {
                "name": item.get("ShortName", ""),
                "language": item.get("Locale", ""),
                "gender": item.get("Gender", ""),
            }
            for item in items
            if item.get("ShortName")
        ]
    except Exception:
        raise HTTPException(status_code=502, detail="Не удалось получить список голосов Edge TTS")

@app.post("/synthesize")
async def synthesize(req: SpeechRequest):
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Текст пуст")

    # Verify the requested voice exists instead of passing arbitrary voice IDs upstream.
    try:
        available = await edge_tts.list_voices()
        allowed = {v.get("ShortName") for v in available}
        if req.voice not in allowed:
            raise HTTPException(status_code=400, detail="Неизвестный голос. Обновите список голосов.")

        chunks = bytearray()
        communicate = edge_tts.Communicate(
            text=text,
            voice=req.voice,
            rate=req.rate,
            pitch=req.pitch,
        )
        async for part in communicate.stream():
            if part.get("type") == "audio":
                chunks.extend(part.get("data", b""))

        if not chunks:
            raise HTTPException(status_code=502, detail="Сервис не вернул аудио")
        return Response(
            content=bytes(chunks),
            media_type="audio/mpeg",
            headers={"Cache-Control": "no-store"},
        )
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=502, detail="Ошибка при синтезе речи Edge TTS")
