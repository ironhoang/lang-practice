import os
import tempfile
import threading
from dataclasses import dataclass, field

from app.config import settings  # noqa: F401 — used for WHISPER_MODEL + WHISPER_LANGUAGE

_model = None
_lock = threading.Lock()


@dataclass
class TranscribeResult:
    transcript: str
    words: list[dict] = field(default_factory=list)


def _get_model():
    global _model
    if _model is None:
        with _lock:
            if _model is None:
                from faster_whisper import WhisperModel
                _model = WhisperModel(
                    settings.WHISPER_MODEL,
                    device="cpu",
                    compute_type="int8",
                )
    return _model


def transcribe(audio_bytes: bytes) -> TranscribeResult:
    model = _get_model()

    with tempfile.NamedTemporaryFile(suffix=".audio", delete=False) as f:
        f.write(audio_bytes)
        temp_path = f.name

    try:
        segments, _ = model.transcribe(
            temp_path,
            beam_size=5,
            word_timestamps=True,
            language=settings.WHISPER_LANGUAGE,
        )

        text_parts: list[str] = []
        words: list[dict] = []
        for segment in segments:
            text_parts.append(segment.text.strip())
            for w in (segment.words or []):
                words.append({
                    "word": w.word.strip(),
                    "start": round(w.start, 3),
                    "end": round(w.end, 3),
                    "score": round(w.probability, 3),
                })

        return TranscribeResult(
            transcript=" ".join(text_parts).strip(),
            words=words,
        )
    finally:
        os.unlink(temp_path)
