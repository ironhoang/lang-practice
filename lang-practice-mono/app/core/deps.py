from fastapi import HTTPException, Request, status

from app.schemas.common import CurrentUser


async def get_current_user(request: Request) -> CurrentUser:
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
    return CurrentUser(
        user_id=user_id,
        username=getattr(request.state, "username", ""),
    )
