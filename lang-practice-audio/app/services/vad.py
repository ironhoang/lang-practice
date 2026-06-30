import subprocess
import threading

import torch

_model = None
_lock = threading.Lock()


def _get_model():
    global _model
    if _model is None:
        with _lock:
            if _model is None:
                from silero_vad import load_silero_vad
                _model = load_silero_vad()
    return _model


def _audio_to_tensor(audio_bytes: bytes) -> torch.Tensor:
    """Decode bất kỳ audio format → 16kHz mono float32 tensor qua ffmpeg."""
    result = subprocess.run(
        [
            "ffmpeg", "-loglevel", "error",
            "-i", "pipe:0",
            "-f", "f32le", "-ar", "16000", "-ac", "1",
            "pipe:1",
        ],
        input=audio_bytes,
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg decode failed: {result.stderr.decode()}")
    return torch.frombuffer(result.stdout, dtype=torch.float32).clone()


def detect_speech(audio_bytes: bytes) -> bool:
    from silero_vad import get_speech_timestamps

    model = _get_model()
    wav = _audio_to_tensor(audio_bytes)
    timestamps = get_speech_timestamps(wav, model, sampling_rate=16000)
    return len(timestamps) > 0
