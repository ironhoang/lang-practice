import asyncio
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.celery_app import celery_app
from app.config import settings
from app.models.audio import AudioResult, AudioSubmission, SubmissionStatus
from app.services.alignment import align
from app.services.asr import transcribe
from app.services.feedback import generate_feedback
from app.services.pronunciation import score_pronunciation
from app.services.storage import download_audio
from app.services.vad import detect_speech


def _make_session() -> async_sessionmaker:
    engine = create_async_engine(
        settings.DATABASE_URL,
        connect_args={"server_settings": {"search_path": settings.DB_SCHEMA}},
    )
    return async_sessionmaker(engine, expire_on_commit=False)


@celery_app.task(name="process_audio", bind=True, max_retries=3)
def process_audio(self, submission_id: str):
    asyncio.run(_process(submission_id))


async def _process(submission_id: str) -> None:
    session_factory = _make_session()

    # Lấy submission details và mark processing
    async with session_factory() as db:
        result = await db.execute(
            select(AudioSubmission).where(AudioSubmission.id == uuid.UUID(submission_id))
        )
        submission = result.scalar_one()
        submission.status = SubmissionStatus.processing
        await db.commit()

        user_audio_url = submission.user_audio_url
        reference_url = submission.reference_url
        target_text = submission.target_text

    # Download audio từ MinIO
    audio_bytes = await asyncio.to_thread(download_audio, user_audio_url)

    # [Step 6] Silero VAD
    has_speech = await asyncio.to_thread(detect_speech, audio_bytes)
    if not has_speech:
        async with session_factory() as db:
            await _set_failed(db, submission_id, "no_speech")
        return

    # [Step 7] ASR — faster-whisper (word_timestamps trong cùng 1 pass)
    asr_result = await asyncio.to_thread(transcribe, audio_bytes)
    transcript = asr_result.transcript

    # [Step 8] Alignment — chuẩn hóa word timestamps từ ASR
    word_alignments = await asyncio.to_thread(align, asr_result.words)

    # [Step 9] Pronunciation score — text comparison + acoustic
    pron_result = await asyncio.to_thread(
        score_pronunciation, audio_bytes, word_alignments, reference_url, target_text
    )
    pronunciation_score = pron_result.score
    mispronounced = pron_result.mispronounced

    # [Step 10] GPT / DeepSeek Feedback
    feedback_text = await asyncio.to_thread(
        generate_feedback,
        target_text,
        transcript,
        pronunciation_score,
        mispronounced or [],
    )

    async with session_factory() as db:
        await _save_result(
            db,
            submission_id,
            transcript=transcript,
            word_alignments=word_alignments,
            pronunciation_score=pronunciation_score,
            mispronounced=mispronounced,
            feedback_text=feedback_text,
        )
        await _set_completed(db, submission_id)


async def _set_failed(db: AsyncSession, submission_id: str, reason: str) -> None:
    result = await db.execute(
        select(AudioSubmission).where(AudioSubmission.id == uuid.UUID(submission_id))
    )
    submission = result.scalar_one()
    submission.status = SubmissionStatus.failed
    submission.failure_reason = reason
    submission.completed_at = datetime.now(timezone.utc)
    await db.commit()


async def _set_completed(db: AsyncSession, submission_id: str) -> None:
    result = await db.execute(
        select(AudioSubmission).where(AudioSubmission.id == uuid.UUID(submission_id))
    )
    submission = result.scalar_one()
    submission.status = SubmissionStatus.completed
    submission.completed_at = datetime.now(timezone.utc)
    await db.commit()


async def _save_result(
    db: AsyncSession,
    submission_id: str,
    transcript: str | None,
    word_alignments: list | None,
    pronunciation_score: float | None,
    mispronounced: list | None,
    feedback_text: str | None,
) -> None:
    existing = await db.execute(
        select(AudioResult).where(AudioResult.submission_id == uuid.UUID(submission_id))
    )
    if existing.scalar_one_or_none():
        return

    db.add(AudioResult(
        submission_id=uuid.UUID(submission_id),
        transcript=transcript,
        word_alignments=word_alignments,
        pronunciation_score=pronunciation_score,
        mispronounced=mispronounced,
        feedback_text=feedback_text,
    ))
    await db.commit()
