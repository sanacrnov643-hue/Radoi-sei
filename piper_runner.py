import gc
import io
import wave
import shutil
import urllib.request
from pathlib import Path

from piper import PiperVoice

MODEL_DIR = Path("models")
MODEL = MODEL_DIR / "ru_RU-dmitri-medium.onnx"

BASE_URL = (
    "https://huggingface.co/rhasspy/piper-voices/"
    "resolve/main/ru/ru_RU/dmitri/medium/"
)

_voice = None


def download_file(url, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)

    if destination.exists() and destination.stat().st_size > 1000:
        return

    temporary = destination.with_suffix(destination.suffix + ".part")

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "RadioTTS"}
    )

    with urllib.request.urlopen(request, timeout=120) as response:
        with open(temporary, "wb") as file:
            shutil.copyfileobj(response, file)

    temporary.replace(destination)


def get_voice():
    global _voice

    if _voice is None:
        download_file(
            BASE_URL + MODEL.name,
            MODEL
        )

        download_file(
            BASE_URL + MODEL.name + ".json",
            Path(str(MODEL) + ".json")
        )

        _voice = PiperVoice.load(str(MODEL))

    return _voice


def synthesize(text: str) -> bytes:
    voice = get_voice()
    output = io.BytesIO()

    with wave.open(output, "wb") as wav_file:
        voice.synthesize_wav(text, wav_file)

    result = output.getvalue()

    output.close()
    gc.collect()

    return result
