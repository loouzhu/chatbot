from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.features.auth.dependence import get_current_user
from app.features.auth.model import User
from app.features.file.knowledge_base.qdrant import QDrantService
from app.features.file.knowledge_base.schema import FileResponse
from app.features.file.knowledge_base.service import get_knowledge_base_files, upload
from app.features.file.oss import OSSService

knowledge_base_router = APIRouter(prefix="/rag", tags=["Rag"])


async def get_qdrant_service() -> AsyncIterator[QDrantService]:
    service = QDrantService()
    try:
        yield service
    finally:
        await service.close()


# 上传文件
@knowledge_base_router.post(
    "/upload",
    response_model=FileResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_file(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    oss_service: OSSService = Depends(OSSService),
    qdrant_service: QDrantService = Depends(get_qdrant_service),
) -> FileResponse:
    return await upload(
        file=file,
        db=db,
        user_id=user.id,
        oss_service=oss_service,
        qdrant_service=qdrant_service,
    )

# 获取所有文件
@knowledge_base_router.get("/all-files", response_model=list[FileResponse])
async def get_all_files(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[FileResponse]:
    return await get_knowledge_base_files(user_id=user.id, db=db)


async def modify_file(address: str): ...


async def delete_file(): ...
