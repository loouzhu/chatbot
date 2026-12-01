from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.features.auth.dependence import get_current_user
from app.features.auth.model import User
from app.features.auth.schemas import (
    EmailLoginRequest,
    PasswordResetRequest,
    PasswordResetVerification,
    PasswordResetVerifyRequest,
    RegisterRequest,
    SendVerifyCodeRequest,
    UsernameLoginRequest,
)
from app.features.auth.service import (
    email_login_user,
    logout_user,
    register_user,
    reset_password,
    send_verify_code,
    username_login_user,
    verify_password_reset_code,
)

auth_router = APIRouter(prefix="/auth", tags=["auth"])


@auth_router.post("/verification-code")
async def verify_code(request: SendVerifyCodeRequest):
    return await send_verify_code(request)


@auth_router.post("/password-reset/verify")
async def confirm_password_reset_code(
    request: PasswordResetVerifyRequest, db: AsyncSession = Depends(get_db)
) -> PasswordResetVerification:
    return await verify_password_reset_code(request, db)


@auth_router.post(
    "/password-reset/complete",
    status_code=status.HTTP_501_NOT_IMPLEMENTED,
    response_class=Response,
)
async def complete_password_reset(
    request: PasswordResetRequest, db: AsyncSession = Depends(get_db)
) -> None:
    await reset_password(request, db)


@auth_router.post("/user")
async def register(request: RegisterRequest, db: AsyncSession = Depends(get_db)):
    return await register_user(request, db)


@auth_router.post("/session")
async def create_session(
    request: EmailLoginRequest | UsernameLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    if isinstance(request, EmailLoginRequest):
        return await email_login_user(request, db)
    return await username_login_user(request, db)


@auth_router.delete("/session")
async def logout(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await logout_user(user=user, db=db)
