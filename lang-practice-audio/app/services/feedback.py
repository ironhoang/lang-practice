from app.config import settings

_SYSTEM_PROMPT = (
    "Bạn là giáo viên tiếng Anh thân thiện. "
    "Trả lời bằng tiếng Việt, ngắn gọn 2–3 câu, không dùng dấu đầu dòng."
)


def _build_prompt(
    target_text: str,
    transcript: str,
    score: float,
    mispronounced: list[dict],
) -> str:
    score_pct = f"{score * 100:.0f}%"
    bad_words = ", ".join(f"'{w['word']}'" for w in mispronounced) if mispronounced else "không có"

    return (
        f"Học viên vừa đọc câu tiếng Anh sau:\n"
        f"  Câu đúng : \"{target_text}\"\n"
        f"  Họ đọc   : \"{transcript}\"\n"
        f"  Điểm phát âm : {score_pct}\n"
        f"  Từ phát âm chưa rõ : {bad_words}\n\n"
        f"Hãy đưa ra nhận xét: khen nếu tốt, động viên nếu chưa tốt, "
        f"gợi ý cụ thể về các từ sai (nếu có)."
    )


def _get_client():
    if settings.LLM_PROVIDER == "deepseek":
        from openai import OpenAI
        return OpenAI(
            api_key=settings.DEEPSEEK_API_KEY,
            base_url="https://api.deepseek.com",
        ), settings.DEEPSEEK_MODEL
    else:
        from openai import OpenAI
        return OpenAI(api_key=settings.OPENAI_API_KEY), settings.OPENAI_MODEL


def _fallback(score: float, mispronounced: list[dict]) -> str:
    if not mispronounced:
        if score >= 0.8:
            return "Phát âm rất tốt! Hãy tiếp tục luyện tập để duy trì kết quả này."
        return "Phát âm khá ổn. Hãy nghe lại bản mẫu và luyện thêm nhé."
    words = ", ".join(f"'{w['word']}'" for w in mispronounced)
    return f"Bạn cần chú ý phát âm các từ: {words}. Hãy nghe mẫu chậm rồi đọc theo từng từ."


def generate_feedback(
    target_text: str,
    transcript: str | None,
    score: float,
    mispronounced: list[dict],
) -> str:
    api_key = (
        settings.DEEPSEEK_API_KEY
        if settings.LLM_PROVIDER == "deepseek"
        else settings.OPENAI_API_KEY
    )
    if not api_key:
        return _fallback(score, mispronounced)

    try:
        client, model = _get_client()
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": _build_prompt(
                        target_text,
                        transcript or "(không nhận ra giọng nói)",
                        score,
                        mispronounced,
                    ),
                },
            ],
            max_tokens=150,
            temperature=0.7,
        )
        return response.choices[0].message.content.strip()
    except Exception:
        return _fallback(score, mispronounced)
