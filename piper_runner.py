import io
import wave
from pathlib import Path
from piper import PiperVoice

MODEL = Path("models/ru_RU-dmitri-medium.onnx")

_voice = None

def synthesize(text: str) -> bytes:
    global _voice

    if not MODEL.exists():
        raise RuntimeError("Piper model not found")

    if _voice is None:
        _voice = PiperVoice.load(str(MODEL))

    output = io.BytesIO()

    with wave.open(output, "wb") as wav_file:
        _voice.synthesize_wav(text, wav_file)

    return output.getvalue()
