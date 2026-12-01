import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.core.security import hash_token
from app.features.auth.model import PasswordResetToken, Token, User
from app.features.auth.schemas import TokenResponse
from app.features.chat.model import Conversation
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession


class AuthRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_user_by_email(self, email: str) -> Optional[User]:
        query = select(User).where(User.email == email)
        user = await self.db.execute(query)
        return user.scalar_one_or_none()

    async def get_user_by_username(self, username: str) -> Optional[User]:
        query = select(User).where(User.username == username)
        user = await self.db.execute(query)
        return user.scalar_one_or_none()

    async def get_user_by_user_id(self, user_id: str) -> Optional[User]:
        query = select(User).where(User.id == user_id)
        user = await self.db.execute(query)
        return user.scalar_one_or_none()

    async def get_user_by_token(self, token: str) -> Optional[User]:
        query = (
            select(User)
            .join(Token, Token.user_id == User.id)
            .where(
                Token.token_hash == hash_token(token),
                Token.expire_at > datetime.now(timezone.utc),
            )
        )
        user = await self.db.execute(query)
        return user.scalar_one_or_none()

    async def get_user_by_conversation_id(self, conversation_id: str) -> Optional[User]:
        query = (
            select(User)
            .join(Conversation, Conversation.user_id == User.id)
            .where(Conversation.id == conversation_id)
        )
        user = await self.db.execute(query)
        return user.scalar_one_or_none()

    async def create_user(
        self, *, email: str, username: str, password_hash: str
    ) -> User:
        user = User(
            email=email,
            username=username,
            password_hash=password_hash,
            status="active",
        )
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def issue_password_reset_token(self, user_id: str) -> str:
        token = secrets.token_urlsafe(32)
        self.db.add(
            PasswordResetToken(
                user_id=user_id,
                token_hash=hash_token(token),
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
            )
        )
        await self.db.commit()
        return token

    async def get_user_for_password_reset(self, email: str, token: str) -> User | None:
        # Lock the user first to serialize resets even with different tokens.
        user = await self.db.scalar(
            select(User).where(User.email == email).with_for_update()
        )
        if user is None:
            return None

        token_id = await self.db.scalar(
            select(PasswordResetToken.id)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.token_hash == hash_token(token),
                PasswordResetToken.expires_at > datetime.now(timezone.utc),
                PasswordResetToken.used_at.is_(None),
            )
            .with_for_update()
        )
        return user if token_id is not None else None

    async def complete_password_reset(self, user: User, password_hash: str) -> None:
        user.password_hash = password_hash
        await self.db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=datetime.now(timezone.utc))
        )
        await self.db.execute(delete(Token).where(Token.user_id == user.id))


class TokenRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_token(self, user_id: str) -> TokenResponse:
        token = secrets.token_urlsafe(32)
        hashed_token = hash_token(token)
        now = datetime.now(timezone.utc)
        expire_at = now + timedelta(days=7)

        await self.db.execute(delete(Token).where(Token.user_id == user_id))
        db_token = Token(
            id=str(uuid.uuid4()),
            token_hash=hashed_token,
            user_id=user_id,
            expire_at=expire_at,
        )
        self.db.add(db_token)
        await self.db.commit()
        await self.db.refresh(db_token)
        return TokenResponse(
            id=db_token.id, token=token, created_at=db_token.created_at
        )

    async def delete_tokens_by_user_id(self, user_id: str):
        query = delete(Token).where(Token.user_id == user_id)
        await self.db.execute(query)
        await self.db.commit()

    # async def get_valid_token(
    #     self,
    #     token_hash: str,
    # ) -> TokenResponse | None:
    #     now = datetime.now(timezone.utc)
    #     query = select(Token).where(
    #         Token.token_hash == token_hash,
    #         Token.expire_at > now,
    #     )
    #     res = await self.db.execute(query)
    #     token = res.one_or_none()
    #     if not token:
    #         return None
    #     return TokenResponse(
    #         id=token.id, token=token.token, created_at=token.created_at
    #     )
