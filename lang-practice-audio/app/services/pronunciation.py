import re
import threading
from dataclasses import dataclass, field

_processor = None
_model = None
_lock = threading.Lock()

_WAV2VEC2_MODEL = "facebook/wav2vec2-base"
_ASR_CONF_THRESHOLD = 0.7


@dataclass
class PronunciationResult:
    score: float
    mispronounced: list[dict] = field(default_factory=list)


def _get_wav2vec2():
    global _processor, _model
    if _model is None:
        with _lock:
            if _model is None:
                from transformers import Wav2Vec2Model, Wav2Vec2Processor
                _processor = Wav2Vec2Processor.from_pretrained(_WAV2VEC2_MODEL)
                _model = Wav2Vec2Model.from_pretrained(_WAV2VEC2_MODEL)
                _model.eval()
    return _processor, _model


def _load_waveform(audio_bytes: bytes):
    import subprocess
    import torch

    result = subprocess.run(
        ["ffmpeg", "-loglevel", "error",
         "-i", "pipe:0",
         "-f", "f32le", "-ar", "16000", "-ac", "1",
         "pipe:1"],
        input=audio_bytes,
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg: {result.stderr.decode()}")
    return torch.frombuffer(result.stdout, dtype=torch.float32).clone()


def _embed(waveform):
    import torch

    processor, model = _get_wav2vec2()
    inputs = processor(waveform.numpy(), sampling_rate=16000, return_tensors="pt")
    with torch.no_grad():
        hidden = model(**inputs).last_hidden_state
    return hidden.mean(dim=1)


def _acoustic_score(user_bytes: bytes, ref_bytes: bytes) -> float:
    import torch

    user_emb = _embed(_load_waveform(user_bytes))
    ref_emb  = _embed(_load_waveform(ref_bytes))
    sim = torch.nn.functional.cosine_similarity(user_emb, ref_emb).item()
    return round((sim + 1) / 2, 3)


def _download(url: str) -> bytes:
    import requests
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    return resp.content


def _normalize(text: str) -> list[str]:
    return re.sub(r"[^\w\s]", "", text.lower()).split()


def _text_comparison(
    transcript: str,
    target_text: str,
    word_alignments: list[dict],
) -> tuple[float, list[dict]]:
    """So sánh từng từ transcript với target → score + danh sách từ sai/thiếu."""
    target_words = _normalize(target_text)
    if not target_words:
        return _asr_confidence_score(word_alignments), []

    # Build ASR confidence map (normalized word → score)
    asr_conf: dict[str, float] = {}
    for w in word_alignments:
        key = re.sub(r"[^\w]", "", w["word"].lower())
        asr_conf[key] = w.get("score", 1.0)

    transcript_set = set(_normalize(transcript))
    mispronounced: list[dict] = []
    correct = 0

    for word in target_words:
        conf = asr_conf.get(word, 0.0)
        if word in transcript_set and conf >= _ASR_CONF_THRESHOLD:
            correct += 1
        elif word in transcript_set:
            # Nghe ra nhưng confidence thấp → phát âm chưa rõ
            mispronounced.append({"word": word, "hint": f"Phát âm '{word}' chưa rõ, thử lại."})
        else:
            # Từ thiếu hẳn trong transcript → sai hoặc nuốt từ
            mispronounced.append({"word": word, "hint": f"Từ '{word}' chưa nghe rõ, hãy đọc lại."})

    score = round(correct / len(target_words), 3)
    return score, mispronounced


def _asr_confidence_score(word_alignments: list[dict]) -> float:
    if not word_alignments:
        return 0.5
    return round(sum(w.get("score", 1.0) for w in word_alignments) / len(word_alignments), 3)


def score_pronunciation(
    audio_bytes: bytes,
    word_alignments: list[dict],
    reference_url: str | None,
    target_text: str = "",
) -> PronunciationResult:
    transcript_words = " ".join(w["word"] for w in word_alignments)

    # Text comparison là nguồn chính (phát hiện từ sai/thiếu)
    text_score, mispronounced = _text_comparison(transcript_words, target_text, word_alignments)

    # Nếu có reference audio, blend thêm acoustic score
    if reference_url:
        try:
            ref_bytes   = _download(reference_url)
            acoustic    = _acoustic_score(audio_bytes, ref_bytes)
            final_score = round(0.65 * text_score + 0.35 * acoustic, 3)
        except Exception:
            final_score = text_score
    else:
        final_score = text_score

    return PronunciationResult(score=final_score, mispronounced=mispronounced)
