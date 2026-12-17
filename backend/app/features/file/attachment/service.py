import asyncio
import logging
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.features.file.attachment.model import Attachment
from app.features.file.attachment.repository import AttachmentRepository
from app.features.file.attachment.schema import (
    AttachmentResponse,
    FileParseStatus,
    FileUploadStatus,
)
from app.features.file.file import file_parse, get_file_type
from app.features.file.oss import OSSService

MAX_FILE_SIZE = 5 * 1024 * 1024
logger = logging.getLogger(__name__)


async def upload_attachment(
    file: UploadFile, *, user_id: str, conversation_id: str, db: AsyncSession
) -> AttachmentResponse:
    file_name = file.filename or "file"
    if len(file_name) > 255:
        raise AppException("附件文件名过长", 422)
    file_type = await get_file_type(file, max_size=MAX_FILE_SIZE)
    pages = await file_parse(file, file_type, max_size=MAX_FILE_SIZE)
    parsed_content = "\n\n".join(page.content for page in pages if page.content.strip())
    if not parsed_content:
        raise AppException("附件没有可用的文本内容", 422)

    attachment_id = str(uuid4())
    object_key = f"attachments/{attachment_id}"
    oss = OSSService()
    await file.seek(0)
    try:
        await oss.store_origin_file(file.file, object_key)
        file_oss_url = await oss.get_file_url(object_key)
        attachment = Attachment(
            id=attachment_id,
            user_id=user_id,
            conversation_id=conversation_id,
            file_name=file_name,
            file_oss_url=file_oss_url,
            parsed_content=parsed_content,
            upload_status=FileUploadStatus.COMPLETED,
            parse_status=FileParseStatus.COMPLETED,
        )
        await AttachmentRepository(db).add(attachment)
    except (Exception, asyncio.CancelledError):
        try:
            await oss.delete_origin_file(object_key)
        except Exception:
            logger.exception("清理附件 %s 的 OSS 原件失败", attachment_id)
        raise
    return AttachmentResponse.model_validate(attachment)
