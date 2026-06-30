import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.audio import SubmissionStatus


class CurrentUser(BaseModel):
    user_id: str
    username: str


class SubmissionResponse(BaseModel):
    submission_id: uuid.UUID
    status: SubmissionStatus
    poll_url: str

    model_config = {"from_attributes": True}


class SubmissionResultResponse(BaseModel):
    submission_id: uuid.UUID
    status: SubmissionStatus
    failure_reason: str | None = None
    transcript: str | None = None
    pronunciation_score: float | None = None
    mispronounced: list | None = None
    feedback_text: str | None = None
    word_alignments: list | None = None
    created_at: datetime
    completed_at: datetime | None = None

    model_config = {"from_attributes": True}
