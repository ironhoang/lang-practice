import uuid

from pydantic import BaseModel


class CurrentUser(BaseModel):
    user_id: str
    username: str


class LevelResponse(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    description: str
    display_order: int
    unit_count: int = 0

    model_config = {"from_attributes": True}


class CategoryResponse(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    description: str
    icon: str
    unit_count: int = 0

    model_config = {"from_attributes": True}


class ExampleResponse(BaseModel):
    id: uuid.UUID
    text: str
    display_order: int
    audio_url: str | None = None

    model_config = {"from_attributes": True}


class PhraseResponse(BaseModel):
    id: uuid.UUID
    text: str
    translation: str
    display_order: int
    audio_url: str | None = None
    examples: list[ExampleResponse]

    model_config = {"from_attributes": True}


class UnitResponse(BaseModel):
    id: uuid.UUID
    title: str
    display_order: int
    category_id: uuid.UUID
    level_id: uuid.UUID

    model_config = {"from_attributes": True}


class UnitDetailResponse(UnitResponse):
    phrases: list[PhraseResponse]
