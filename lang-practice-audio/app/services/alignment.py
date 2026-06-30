def align(words: list[dict]) -> list[dict]:
    """
    Nhận word list từ ASR (faster-whisper word_timestamps),
    trả về danh sách chuẩn hóa [{word, start, end, score}].

    Có thể swap implementation này bằng WhisperX forced alignment sau này
    mà không cần thay đổi interface của task.
    """
    return [
        {
            "word": w["word"],
            "start": w["start"],
            "end": w["end"],
            "score": w.get("score", 1.0),
        }
        for w in words
        if w.get("word")
    ]
