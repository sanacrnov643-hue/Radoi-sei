
import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

import edge_tts


# Настройка журналирования ошибок для Render
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("RadioTTS")


app = FastAPI(
    title="RadioTTS Edge TTS Backend",
    version="1.0.0"
)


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
    rate: str = Field(
        default="+0%",
        pattern=r"^[+-](?:[0-9]|[1-9][0-9])%$"
    )
    pitch: str = Field(
        default="+0Hz",
        pattern=r"^[+-](?:[0-9]|[1-9][0-9]|[1-4][0-9][0-9])Hz$"
    )


@app.get("/")
async def root():
    return {
        "service": "RadioTTS Edge TTS Backend",
        "status": "ok"
    }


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
        logger.exception("RadioTTS: Failed to load voices")

        raise HTTPException(
            status_code=502,
            detail="Не удалось получить список голосов Edge TTS"
        )


@app.post("/synthesize")
async def synthesize(req: SpeechRequest):

    text = req.text.strip()

    if not text:
        raise HTTPException(
            status_code=400,
            detail="Текст пуст"
        )

    try:
        # Получаем список доступных голосов
        available = await edge_tts.list_voices()

        allowed = {
            voice.get("ShortName")
            for voice in available
        }

        # Проверяем выбранный голос
        if req.voice not in allowed:
            raise HTTPException(
                status_code=400,
                detail="Неизвестный голос. Обновите список голосов."
            )

        # Создаём запрос на синтез речи
        chunks = bytearray()

        communicate = edge_tts.Communicate(
            text=text,
            voice=req.voice,
            rate=req.rate,
            pitch=req.pitch,
        )

        # Получаем аудиоданные
        async for part in communicate.stream():
            if part.get("type") == "audio":
                chunks.extend(part.get("data", b""))

        # Проверяем, вернулось ли аудио
        if not chunks:
            logger.error(
                "RadioTTS: Edge TTS returned empty audio. Voice: %s",
                req.voice
            )

            raise HTTPException(
                status_code=502,
                detail="Сервис не вернул аудио"
            )

        # Возвращаем MP3
        return Response(
            content=bytes(chunks),
            media_type="audio/mpeg",
            headers={
                "Cache-Control": "no-store"
            },
        )

    except HTTPException:
        raise

    except Exception:
        # Записываем настоящую причину ошибки в Render Logs
        logger.exception(
            "RadioTTS: Edge TTS synthesis failed. Voice: %s",
            req.voice
        )

        raise HTTPException(
            status_code=502,
            detail="Ошибка при синтезе речи Edge TTS"
        )
