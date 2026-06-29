import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.database import get_db
from app.models.progress import UserCategory, UserUnitProgress, UnitStatus
from app.schemas.progress import (
    CategoryChooseRequest,
    CurrentUser,
    UnitProgressResponse,
    UnitProgressUpdateRequest,
    UserCategoryResponse,
)

router = APIRouter()


@router.get("/categories", response_model=list[UserCategoryResponse])
async def get_my_categories(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(UserCategory).where(UserCategory.user_id == uuid.UUID(current_user.user_id))
    )
    return result.scalars().all()


@router.post("/categories", response_model=list[UserCategoryResponse], status_code=status.HTTP_201_CREATED)
async def choose_categories(
    body: CategoryChooseRequest,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = uuid.UUID(current_user.user_id)

    # Xóa lựa chọn cũ và thay bằng lựa chọn mới
    await db.execute(delete(UserCategory).where(UserCategory.user_id == user_id))
    for category_id in body.category_ids:
        db.add(UserCategory(user_id=user_id, category_id=category_id))

    await db.commit()

    result = await db.execute(select(UserCategory).where(UserCategory.user_id == user_id))
    return result.scalars().all()


@router.get("/units/{unit_id}/progress", response_model=UnitProgressResponse)
async def get_unit_progress(
    unit_id: uuid.UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = uuid.UUID(current_user.user_id)
    result = await db.execute(
        select(UserUnitProgress).where(
            UserUnitProgress.user_id == user_id,
            UserUnitProgress.unit_id == unit_id,
        )
    )
    progress = result.scalar_one_or_none()
    if not progress:
        # Trả về not_started nếu chưa có record
        return UnitProgressResponse(
            unit_id=unit_id,
            status=UnitStatus.not_started,
            started_at=None,
            completed_at=None,
        )
    return progress


@router.post("/units/{unit_id}/progress", response_model=UnitProgressResponse)
async def update_unit_progress(
    unit_id: uuid.UUID,
    body: UnitProgressUpdateRequest,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = uuid.UUID(current_user.user_id)
    result = await db.execute(
        select(UserUnitProgress).where(
            UserUnitProgress.user_id == user_id,
            UserUnitProgress.unit_id == unit_id,
        )
    )
    progress = result.scalar_one_or_none()
    now = datetime.now(timezone.utc)

    if not progress:
        progress = UserUnitProgress(user_id=user_id, unit_id=unit_id, status=body.status)
        db.add(progress)

    progress.status = body.status
    if body.status == UnitStatus.in_progress and not progress.started_at:
        progress.started_at = now
    if body.status == UnitStatus.completed and not progress.completed_at:
        progress.completed_at = now

    await db.commit()
    await db.refresh(progress)
    return progress
