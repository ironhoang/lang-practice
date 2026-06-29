import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.progress import UnitStatus


class CurrentUser(BaseModel):
    user_id: str
    username: str


class CategoryChooseRequest(BaseModel):
    category_ids: list[uuid.UUID]


class UserCategoryResponse(BaseModel):
    category_id: uuid.UUID
    chosen_at: datetime

    model_config = {"from_attributes": True}


class UnitProgressResponse(BaseModel):
    unit_id: uuid.UUID
    status: UnitStatus
    started_at: datetime | None
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class UnitProgressUpdateRequest(BaseModel):
    status: UnitStatus
