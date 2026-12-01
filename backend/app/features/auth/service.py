import secrets

from passlib.context import CryptContext
from redis.exceptions import WatchError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.cache.key import build_cache_key, send_limit_key, verify_code_key
from app.core.exceptions import AppException
from app.core.security import hash_code
from app.db.redis import redis_client
from app.features.auth.model import User
from app.features.auth.repository import AuthRepository, TokenRepository
from app.features.auth.schemas import (
    EmailLoginRequest,
    LoginResponse,
    LogoutResponse,
    PasswordResetRequest,
    PasswordResetVerification,
    PasswordResetVerifyRequest,
    Purpose,
    RegisterRequest,
    RegisterResponse,
    SendVerifyCodeRequest,
    SendVerifyCodeResponse,
    UsernameLoginRequest,
    UserResponse,
)
from app.integrations.email.client import EmailClient


def verify_password(password: str, hashed_password: str) -> bool:
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    return pwd_context.verify(password, hashed_password)


def to_user_response(user: User) -> UserResponse:
    return UserResponse(
        email=user.email,
        username=user.username,
        status=user.status,
        created_at=user.created_at,
    )


async def generate_verify_code(email: str, purpose: str = "register") -> str:
    if isinstance(purpose, Purpose):
        purpose = purpose.value
    verify_code = str(100000 + secrets.randbelow(900000))
    code_key = verify_code_key("auth", purpose, email)
    limit_key = send_limit_key("auth", purpose, email)

    if not await redis_client.set(name=limit_key, value="1", ex=60, nx=True):
        raise AppException("请稍后再试", "RATE_LIMITED", 400)

    await redis_client.set(name=code_key, value=verify_code, ex=300)
    return verify_code


async def send_verify_code(request: SendVerifyCodeRequest):
    verify_code = await generate_verify_code(
        email=str(request.email), purpose=request.purpose
    )
    email_client = EmailClient()
    res = await email_client.send_mail(
        email=str(request.email),
        username=request.username,
        code=verify_code,
    )
    print(res)
    return SendVerifyCodeResponse(
        message="发送验证码成功",
        code="SUCCESS",
    )


async def _consume_password_reset_code(
    code_key: str, attempts_key: str, submitted_code: str
) -> bool:
    for _ in range(3):
        try:
            async with redis_client.pipeline() as transaction:
                await transaction.watch(code_key, attempts_key)
                code, attempts = await transaction.mget(code_key, attempts_key)
                if code is None:
                    return False

                matches = secrets.compare_digest(code, submitted_code)
                failed_attempts = int(attempts or 0)
                remaining_ms = None
                if not matches and failed_attempts == 0:
                    remaining_ms = await transaction.pttl(code_key)
                    if remaining_ms <= 0:
                        return False

                transaction.multi()
                if matches or failed_attempts >= 4:
                    transaction.delete(code_key, attempts_key)
                elif remaining_ms is not None:
                    transaction.set(attempts_key, 1, px=remaining_ms)
                else:
                    transaction.incr(attempts_key)
                await transaction.execute()
                return matches
        except WatchError:
            continue

    raise AppException("验证请求过于频繁，请稍后重试", "RATE_LIMITED", 429)


async def verify_password_reset_code(
    request: PasswordResetVerifyRequest, db: AsyncSession
) -> PasswordResetVerification:
    repository = AuthRepository(db)
    user = await repository.get_user_by_email(request.email)
    if user is None:
        raise AppException("验证码不正确或已失效", "INVALID_VERIFY_CODE", 400)

    purpose = Purpose.PASSWORD_RESET.value
    code_key = verify_code_key("auth", purpose, request.email)
    attempts_key = build_cache_key(
        business="auth", purpose=purpose, identifier=request.email, resource="attempts"
    )
    verified = await _consume_password_reset_code(
        code_key, attempts_key, request.verify_code
    )
    if not verified:
        raise AppException("验证码不正确或已失效", "INVALID_VERIFY_CODE", 400)

    token = await repository.issue_password_reset_token(user.id)
    return PasswordResetVerification(reset_token=token)


async def reset_password(request: PasswordResetRequest, db: AsyncSession) -> None:
    repository = AuthRepository(db)
    async with db.begin():
        user = await repository.get_user_for_password_reset(
            request.email, request.reset_token
        )
        if user is None:
            raise AppException(
                "重置凭证无效或已失效，请重新验证邮箱", "INVALID_RESET_TOKEN", 400
            )

        password_hash = await run_in_threadpool(hash_code, request.new_password)
        await repository.complete_password_reset(user, password_hash)


async def register_user(request: RegisterRequest, db: AsyncSession) -> RegisterResponse:
    repository = AuthRepository(db)
    username = request.username
    email = str(request.email)
    password_hash = hash_code(request.password)
    verify_code = await redis_client.get(verify_code_key("auth", "register", email))

    if await repository.get_user_by_email(request.email):
        raise AppException("邮箱已被注册", "EMAIL_EXISTS", 400)

    if await repository.get_user_by_username(request.username):
        raise AppException("用户名已被占用", "USERNAME_EXISTS", 400)

    if request.verify_code != str(verify_code):
        raise AppException("验证码不正确", "INVALID_VERIFY_CODE", 400)

    await repository.create_user(
        email=email,
        username=username,
        password_hash=password_hash,
    )
    await redis_client.delete(verify_code_key("auth", "register", email))
    return RegisterResponse(
        message="注册成功",
        code="SUCCESS",
    )


async def email_login_user(
    request: EmailLoginRequest, db: AsyncSession
) -> LoginResponse:
    user_repository = AuthRepository(db)
    token_repository = TokenRepository(db)

    email = str(request.email)
    verify_code = await redis_client.get(verify_code_key("auth", "login", email))
    if request.verify_code != str(verify_code):
        raise AppException("验证码不正确", "INVALID_VERIFY_CODE", 400)
    await redis_client.delete(verify_code_key("auth", "login", email))

    user = await user_repository.get_user_by_email(email)
    if not user:
        raise AppException("未注册的邮箱", "EMAIL_NOT_FOUND", 400)
    token = await token_repository.create_token(user.id)
    return LoginResponse(
        token=token,
        user=to_user_response(user),
        message="登录成功",
        code="SUCCESS",
    )


async def username_login_user(
    request: UsernameLoginRequest, db: AsyncSession
) -> LoginResponse:
    token_repository = TokenRepository(db)
    user_repository = AuthRepository(db)
    user = await user_repository.get_user_by_username(request.username)

    if not user or not verify_password(request.password, user.password_hash):
        raise AppException("用户名或密码错误", "INVALID_PASSWORD", 400)

    token = await token_repository.create_token(user.id)

    return LoginResponse(
        token=token,
        user=to_user_response(user),
        message="登录成功",
        code="SUCCESS",
    )


async def logout_user(user: User, db: AsyncSession) -> LogoutResponse:
    token_repository = TokenRepository(db)
    await token_repository.delete_tokens_by_user_id(user.id)
    return LogoutResponse(
        message="退出登录成功",
        code="SUCCESS",
    )
