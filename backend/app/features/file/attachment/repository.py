from collections.abc import Sequence

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.features.file.attachment.model import Attachment
from app.features.file.attachment.schema import FileParseStatus, FileUploadStatus


class AttachmentRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def add(self, attachment: Attachment) -> None:
        self.db.add(attachment)
        await self.db.commit()

    async def get_by_ids(
        self, attachment_ids: Sequence[str], *, user_id: str, conversation_id: str
    ) -> list[Attachment]:
        result = await self.db.scalars(
            select(Attachment).where(
                Attachment.id.in_(attachment_ids),
                Attachment.user_id == user_id,
                Attachment.conversation_id == conversation_id,
            )
        )
        return list(result)

    async def bind_to_message(
        self,
        attachment_ids: Sequence[str],
        *,
        user_id: str,
        conversation_id: str,
        message_id: str,
    ) -> None:
        result = await self.db.execute(
            update(Attachment)
            .where(
                Attachment.id.in_(attachment_ids),
                Attachment.user_id == user_id,
                Attachment.conversation_id == conversation_id,
                Attachment.message_id.is_(None),
                Attachment.upload_status == FileUploadStatus.COMPLETED,
                Attachment.parse_status == FileParseStatus.COMPLETED,
            )
            .values(message_id=message_id)
        )
        if result.rowcount != len(attachment_ids):
            raise AppException("部分附件已经绑定或不可用", 409)
