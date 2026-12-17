from collections.abc import Sequence
from typing import Literal, Optional
from uuid import uuid4

from fastapi import Depends
from sqlalchemy import delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.db.session import get_db
from app.features.auth.model import User
from app.features.chat.constant import (
    DEFAULT_CONVERSATION_TITLE,
    MessageActiveStatus,
    MessageTerminalStatus,
)
from app.features.chat.model import Conversation, Memory, Message
from app.features.chat.schema import HistoryConversationResponse
from app.features.file.attachment.repository import AttachmentRepository


class ChatRepository:
    def __init__(self, db: AsyncSession = Depends(get_db)):
        self.db = db

    async def get_user_by_id(self, user_id: str) -> User | None:
        result = await self.db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    # 添加一条Message
    async def add_message(
        self,
        message: Message,
        *,
        attachment_ids: Sequence[str] = (),
        user_id: str | None = None,
    ):
        try:
            self.db.add(message)
            if attachment_ids:
                if user_id is None:
                    raise ValueError("绑定附件时必须提供用户标识")
                await self.db.flush()
                await AttachmentRepository(self.db).bind_to_message(
                    attachment_ids,
                    user_id=user_id,
                    conversation_id=message.conversation_id,
                    message_id=message.id,
                )
            await self.db.commit()
        except Exception:
            await self.db.rollback()
            raise
        await self.db.refresh(message)
        return message

    # 更新一条Message
    async def update_message(self, message: Message):
        exist_message = await self.find_message(
            conversation_id=message.conversation_id,
            message_id=message.id,
        )

        if exist_message is None:
            raise AppException("消息不存在", 404)

        if (
            exist_message.status in MessageTerminalStatus
            and message.status != exist_message.status
        ):
            raise AppException("终态不能修改", 409)

        query = (
            update(Message)
            .where(
                Message.conversation_id == message.conversation_id,
                Message.id == message.id,
                Message.status.in_(MessageActiveStatus),
            )
            .values(
                content=message.content,
                status=message.status,
                error_code=message.error_code,
                error_message=message.error_message,
                input_tokens=message.input_tokens,
                output_tokens=message.output_tokens,
                total_tokens=message.total_tokens,
            )
        )
        await self.db.execute(query)
        await self.db.commit()
        await self.db.refresh(exist_message)
        return exist_message

    # 添加一条Conversation
    async def add_conversation(self, conversation: Conversation):
        self.db.add(conversation)
        await self.db.commit()
        await self.db.refresh(conversation)

    # 获取当前对话
    async def get_conversation_by_id(self, conversation_id: str) -> Conversation | None:
        query = select(Conversation).where(Conversation.id == conversation_id)
        res = await self.db.execute(query)
        return res.scalar_one_or_none()

    # 拿到当前对话的messages
    async def get_history_messages(
        self,
        conversation_id: str,
        limit: Optional[int] = None,
        order: Optional[Literal["asc", "desc"]] = "asc",
    ) -> list[Message]:
        order_by = (
            (Message.created_at.asc(), Message.id.asc())
            if order == "asc"
            else (Message.created_at.desc(), Message.id.desc())
        )
        result = await self.db.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(*order_by)
            .limit(limit)
        )
        return list(result.scalars().all())

    # 获取对话的历史记录列表
    async def get_all_history_conversations(
        self, user_id: str
    ) -> list[HistoryConversationResponse]:
        rows = await self.db.execute(
            select(Conversation.id, Conversation.title, Conversation.created_at)
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc())
        )
        result = rows.all()
        return [
            HistoryConversationResponse(
                id=conversation.id,
                title=conversation.title,
                created_at=conversation.created_at,
            )
            for conversation in result
        ]

    # 删除一条对话历史记录
    async def delete_conversation(self, conversation_id: str):
        result = await self.db.execute(
            delete(Conversation).where(Conversation.id == conversation_id)
        )
        await self.db.commit()
        return result.rowcount > 0  # type: ignore

    # 设置当前对话标题
    async def set_title(
        self, conversation_id: str, title: str, *, only_if_default: bool = False
    ) -> bool:
        query = update(Conversation).where(Conversation.id == conversation_id)
        if only_if_default:
            query = query.where(Conversation.title == DEFAULT_CONVERSATION_TITLE)
        result = await self.db.execute(query.values(title=title))
        await self.db.commit()
        return result.rowcount > 0  # type: ignore

    # 查找一条message
    async def find_message(self, conversation_id: str, message_id: str):
        result = await self.db.execute(
            select(Message).where(
                Message.id == message_id, Message.conversation_id == conversation_id
            )
        )
        return result.scalar_one_or_none()

    # 更新当前对话摘要
    async def update_summary(
        self,
        conversation_id: str,
        summary: str,
        through_message_id: str,
        expected_through_message_id: str | None,
    ) -> bool:
        query = (
            update(Conversation)
            .where(Conversation.id == conversation_id)
            .where(
                Conversation.summarized_through_message_id
                == expected_through_message_id
            )
            .values(
                summary=summary,
                summarized_through_message_id=through_message_id,
            )
        )
        res = await self.db.execute(query)
        await self.db.commit()
        return res.rowcount > 0  # type: ignore

    # 更新当前用户的长期记忆
    async def update_long_term_memory(
        self,
        user_id: str,
        new_long_term_memory: str,
    ):
        query = insert(Memory).values(
            id=str(uuid4()),
            user_id=user_id,
            value=new_long_term_memory,
        )
        res = await self.db.execute(query)
        await self.db.commit()
        return res.rowcount > 0  # type: ignore

    # 获取当前用户的长期记忆
    async def get_long_term_memory(
        self,
        user_id: str,
    ) -> list[Memory]:
        query = (
            select(Memory)
            .where(Memory.user_id == user_id, Memory.status == "active")
            .order_by(Memory.updated_at.desc(), Memory.id.desc())
        )
        res = await self.db.execute(query)
        return list(res.scalars().all())
