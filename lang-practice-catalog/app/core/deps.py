from fastapi import Header, HTTPException, status

from app.schemas.content import CurrentUser


async def get_current_user(
    x_user_id: str | None = Header(default=None),
    x_username: str | None = Header(default=None),
) -> CurrentUser:
    # Gateway đã verify JWT và inject các header này — service chỉ cần đọc
    if not x_user_id:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
    return CurrentUser(user_id=x_user_id, username=x_username or "")
