import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.database import get_db
from app.models.user import UserProfile
from app.schemas.common import CurrentUser
from app.schemas.user import LevelUpdateRequest, ProfileResponse, ProfileUpdateRequest

router = APIRouter()


async def _get_profile_or_404(user_id: str, db: AsyncSession) -> UserProfile:
    result = await db.execute(select(UserProfile).where(UserProfile.id == uuid.UUID(user_id)))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Profile chưa được tạo")
    return profile


@router.get("/me", response_model=ProfileResponse)
async def get_me(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await _get_profile_or_404(current_user.user_id, db)


@router.patch("/me", response_model=ProfileResponse)
async def update_me(
    body: ProfileUpdateRequest,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile = await _get_profile_or_404(current_user.user_id, db)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    await db.commit()
    await db.refresh(profile)
    return profile


@router.patch("/me/level", response_model=ProfileResponse)
async def update_level(
    body: LevelUpdateRequest,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile = await _get_profile_or_404(current_user.user_id, db)
    profile.current_level_id = body.level_id
    await db.commit()
    await db.refresh(profile)
    return profile


@router.patch("/me/onboarding-complete", response_model=ProfileResponse)
async def complete_onboarding(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile = await _get_profile_or_404(current_user.user_id, db)
    profile.onboarding_completed = True
    await db.commit()
    await db.refresh(profile)
    return profile
