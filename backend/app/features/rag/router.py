from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.features.auth.dependence import get_current_user
from app.features.auth.model import User
from app.features.rag.schema import FileResponse
from app.features.rag.service import OSSService, get_knowledge_base_files

rag_router = APIRouter(prefix="/rag", tags=["Rag"])


async def get_rag_service() -> OSSService:
    return OSSService()


# 上传文件
@rag_router.post(
    "/upload",
    response_model=FileResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_file(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    service: OSSService = Depends(get_rag_service),
) -> FileResponse:
    return await service.upload(file=file, db=db, user_id=user.id)


@rag_router.get("/all-files", response_model=list[FileResponse])
async def get_all_files(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[FileResponse]:
    return await get_knowledge_base_files(user_id=user.id, db=db)


async def modify_file(address: str): ...


async def delete_file(): ...
