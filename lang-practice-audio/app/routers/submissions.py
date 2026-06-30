import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.database import get_db
from app.models.audio import AudioResult, AudioSubmission, ExerciseType, SubmissionStatus
from app.schemas.audio import CurrentUser, SubmissionResponse, SubmissionResultResponse
from app.services import storage
from app.tasks.process_audio import process_audio

router = APIRouter()

ALLOWED_CONTENT_TYPES = {"audio/wav", "audio/webm", "audio/ogg", "audio/mpeg", "audio/mp4"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


@router.post("/submissions", response_model=SubmissionResponse, status_code=status.HTTP_201_CREATED)
async def create_submission(
    file: UploadFile,
    exercise_type: Annotated[ExerciseType, Form()],
    target_id: Annotated[uuid.UUID, Form()],
    target_text: Annotated[str, Form()],
    reference_url: Annotated[str | None, Form()] = None,
    unit_id: Annotated[uuid.UUID | None, Form()] = None,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported file type: {file.content_type}",
        )

    file_bytes = await file.read()
    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="File exceeds 10 MB")

    submission_id = uuid.uuid4()
    ext = (file.filename or "audio").rsplit(".", 1)[-1] if "." in (file.filename or "") else "webm"
    object_key = f"{current_user.user_id}/{submission_id}.{ext}"

    try:
        audio_url = await _run_upload(file_bytes, object_key)
    except Exception as exc:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Storage upload failed") from exc

    submission = AudioSubmission(
        id=submission_id,
        user_id=uuid.UUID(current_user.user_id),
        unit_id=unit_id,
        exercise_type=exercise_type,
        target_id=target_id,
        target_text=target_text,
        reference_url=reference_url,
        user_audio_url=audio_url,
        status=SubmissionStatus.pending,
    )
    db.add(submission)
    await db.commit()

    process_audio.delay(str(submission_id))

    return SubmissionResponse(
        submission_id=submission.id,
        status=submission.status,
        poll_url=f"/audio/submissions/{submission.id}",
    )


@router.get("/submissions/{submission_id}", response_model=SubmissionResultResponse)
async def get_submission(
    submission_id: uuid.UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AudioSubmission).where(
            AudioSubmission.id == submission_id,
            AudioSubmission.user_id == uuid.UUID(current_user.user_id),
        )
    )
    submission = result.scalar_one_or_none()
    if not submission:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Submission not found")

    result_row = await db.execute(
        select(AudioResult).where(AudioResult.submission_id == submission_id)
    )
    audio_result = result_row.scalar_one_or_none()

    return SubmissionResultResponse(
        submission_id=submission.id,
        status=submission.status,
        failure_reason=submission.failure_reason,
        created_at=submission.created_at,
        completed_at=submission.completed_at,
        transcript=audio_result.transcript if audio_result else None,
        pronunciation_score=audio_result.pronunciation_score if audio_result else None,
        mispronounced=audio_result.mispronounced if audio_result else None,
        feedback_text=audio_result.feedback_text if audio_result else None,
        word_alignments=audio_result.word_alignments if audio_result else None,
    )


async def _run_upload(file_bytes: bytes, object_key: str) -> str:
    import asyncio
    return await asyncio.to_thread(storage.upload_audio, file_bytes, object_key)
