from fastapi import Header, HTTPException, status

from app.schemas.user import CurrentUser


async def get_current_user(
    x_user_id: str | None = Header(default=None),
    x_username: str | None = Header(default=None),
) -> CurrentUser:
    # Gateway đã verify JWT — service chỉ đọc header
    if not x_user_id:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
    return CurrentUser(user_id=x_user_id, username=x_username or "")
