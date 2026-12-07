import io
import logging
import wave

import lameenc
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from piper_runner import synthesize

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("RadioTTS")

app = FastAPI(title="RadioTTS Piper Backend", version="2.0.1")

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
    return {"service": "RadioTTS Piper Backend", "status": "ok"}


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/voices")
async def voices():
    return [
        {
            "name": "ru-RU-DmitriNeural",
            "language": "ru-RU",
            "gender": "Male",
        }
    ]


def wav_to_mp3(wav_data: bytes) -> bytes:
    with wave.open(io.BytesIO(wav_data), "rb") as wav_file:
        channels = wav_file.getnchannels()
        sample_rate = wav_file.getframerate()
        sample_width = wav_file.getsampwidth()
        pcm_data = wav_file.readframes(wav_file.getnframes())

    if sample_width != 2:
        raise RuntimeError("Piper returned unsupported WAV format")

    encoder = lameenc.Encoder()
    encoder.set_bit_rate(128)
    encoder.set_in_sample_rate(sample_rate)
    encoder.set_out_sample_rate(sample_rate)
    encoder.set_channels(channels)
    encoder.set_quality(5)

    return bytes(encoder.encode(pcm_data) + encoder.flush())


@app.post("/synthesize")
async def synthesize_endpoint(req: SpeechRequest):
    text = req.text.strip()

    if not text:
        raise HTTPException(status_code=400, detail="Текст пуст")

    if req.voice not in (
        "ru-RU-DmitriNeural",
        "ru_RU-dmitri-medium",
    ):
        raise HTTPException(status_code=400, detail="Неизвестный голос")

    try:
        wav_data = synthesize(text)
        mp3_data = wav_to_mp3(wav_data)

        if not mp3_data:
            raise RuntimeError("MP3 conversion returned empty audio")

        return Response(
            content=bytes(mp3_data),
            media_type="audio/mpeg",
            headers={"Cache-Control": "no-store"},
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception("RadioTTS Piper synthesis failed")
        raise HTTPException(
            status_code=502,
            detail="Ошибка при синтезе речи Piper",
        )
