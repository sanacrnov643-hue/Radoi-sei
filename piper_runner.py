
import subprocess
import tempfile
from pathlib import Path

MODEL = Path("models/ru_RU-dmitri-medium.onnx")

def synthesize(text: str) -> bytes:
    if not MODEL.exists():
        raise RuntimeError("Piper voice model not found")

    with tempfile.TemporaryDirectory() as temp_dir:
        output = Path(temp_dir) / "speech.wav"

        subprocess.run(
            [
                "piper",
                "--model", str(MODEL),
                "--output_file", str(output),
            ],
            input=text,
            text=True,
            capture_output=True,
            check=True,
            timeout=120,
        )

        return output.read_bytes()
