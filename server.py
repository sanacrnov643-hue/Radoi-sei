import io
import gc
import wave
import logging
import tempfile

import lameenc
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from piper_runner import get_voice

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("RadioTTS")

app = FastAPI(title="RadioTTS Piper Backend", version="2.1.1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=12000)
    voice: str = Field(min_length=3, max_length=100)
    rate: str = Field(default="+0%")
    pitch: str = Field(default="+0Hz")


@app.get("/")
async def root():
    return {"service": "RadioTTS Piper Backend", "status": "ok"}


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/voices")
async def voices():
    return [{
        "name": "ru-RU-DmitriNeural",
        "language": "ru-RU",
        "gender": "Male",
    }]


def split_text(text, limit=400):
    words = text.split()
    chunks = []
    current = ""

    for word in words:
        candidate = (current + " " + word).strip()

        if len(candidate) > limit and current:
            chunks.append(current)
            current = word
        else:
            current = candidate

    if current:
        chunks.append(current)

    return chunks


def synthesize_mp3(text):
    voice = get_voice()
    encoder = None

    with tempfile.TemporaryFile() as output:
        for chunk in split_text(text):
            wav_buffer = io.BytesIO()

            with wave.open(wav_buffer, "wb") as wav_file:
                voice.synthesize_wav(chunk, wav_file)

            wav_buffer.seek(0)

            with wave.open(wav_buffer, "rb") as wav_file:
                channels = wav_file.getnchannels()
                sample_rate = wav_file.getframerate()
                sample_width = wav_file.getsampwidth()
                pcm_data = wav_file.readframes(wav_file.getnframes())

            if sample_width != 2:
                raise RuntimeError("Unsupported WAV format")

            if encoder is None:
                encoder = lameenc.Encoder()
                encoder.set_bit_rate(128)
                encoder.set_in_sample_rate(sample_rate)
                encoder.set_out_sample_rate(sample_rate)
                encoder.set_channels(channels)
                encoder.set_quality(5)

            encoded = encoder.encode(pcm_data)

            if encoded:
                output.write(encoded)

            wav_buffer.close()
            del pcm_data, encoded, wav_buffer
            gc.collect()

        if encoder is None:
            raise RuntimeError("No audio generated")

        final_data = encoder.flush()
        if final_data:
            output.write(final_data)

        output.seek(0)
        return output.read()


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
        mp3_data = synthesize_mp3(text)

        if not mp3_data:
            raise RuntimeError("Empty MP3")

        return Response(
            content=mp3_data,
            media_type="audio/mpeg",
            headers={"Cache-Control": "no-store"},
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception("RadioTTS synthesis failed")
        raise HTTPException(
            status_code=502,
            detail="Ошибка при синтезе речи Piper",
        )
