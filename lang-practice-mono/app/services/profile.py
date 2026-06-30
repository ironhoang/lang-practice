import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import UserProfile


async def create_profile(user_id: str, username: str, db: AsyncSession) -> None:
    profile = UserProfile(
        id=uuid.UUID(user_id),
        username=username,
        display_name=username,
    )
    db.add(profile)
    await db.flush()
