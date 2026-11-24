from fastapi import APIRouter

from app.features.shared.schema import UploadFileResponse

shared_roter = APIRouter(prefix="shared", tags=["Shared"])


# 上传文件
@shared_roter.post("/upload_file", response_model=UploadFileResponse)
async def upload_file(): ...
