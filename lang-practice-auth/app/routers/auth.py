import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.grpc.client import user_service_client
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.database import get_db
from app.models.user import AuthUser
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
    VerifyTokenRequest,
    VerifyTokenResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(
        select(AuthUser).where(
            (AuthUser.email == body.email) | (AuthUser.username == body.username)
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Email hoặc username đã tồn tại")

    user = AuthUser(
        email=body.email,
        username=body.username,
        hashed_password=hash_password(body.password),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    # Tạo profile trong user-service qua gRPC — fire and forget, không rollback nếu lỗi
    try:
        await user_service_client.create_profile(str(user.id), user.username, user.username)
    except Exception:
        logger.warning("Không thể tạo profile cho user %s qua gRPC", user.id)

    return user


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AuthUser).where(AuthUser.email == body.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(body.password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Email hoặc mật khẩu không đúng")

    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Tài khoản đã bị khóa")

    return TokenResponse(
        access_token=create_access_token(str(user.id), user.username),
        refresh_token=create_refresh_token(str(user.id)),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(body: RefreshRequest, db: AsyncSession = Depends(get_db)):
    payload = decode_token(body.refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Refresh token không hợp lệ")

    result = await db.execute(select(AuthUser).where(AuthUser.id == payload["sub"]))
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Người dùng không tồn tại hoặc đã bị khóa")

    return TokenResponse(
        access_token=create_access_token(str(user.id), user.username),
        refresh_token=create_refresh_token(str(user.id)),
    )


@router.post("/verify", response_model=VerifyTokenResponse)
async def verify(body: VerifyTokenRequest):
    """Internal endpoint — chỉ gọi được trong Docker network, không expose qua Nginx."""
    payload = decode_token(body.token)
    if not payload or payload.get("type") != "access":
        return VerifyTokenResponse(user_id="", username="", is_valid=False)

    return VerifyTokenResponse(
        user_id=payload["sub"],
        username=payload["username"],
        is_valid=True,
    )
