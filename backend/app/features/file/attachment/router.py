from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.features.auth.dependence import get_current_user
from app.features.auth.model import User
from app.features.chat.repository import ChatRepository
from app.features.chat.utils import require_conversation_access
from app.features.file.attachment.schema import AttachmentResponse
from app.features.file.attachment.service import upload_attachment

attachment_router = APIRouter(prefix="/conversation", tags=["Attachment"])


@attachment_router.post(
    "/{conversation_id}/attachment",
    response_model=AttachmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_conversation_attachment(
    conversation_id: str,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AttachmentResponse:
    await require_conversation_access(user.id, conversation_id, ChatRepository(db))
    return await upload_attachment(
        file, user_id=user.id, conversation_id=conversation_id, db=db
    )
