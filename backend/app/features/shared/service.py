from fastapi import File, UploadFile

from app.core.exceptions import AppException

ALLOW_FILE_TYPE = {"application/pdf"}


async def upload_fille(file: UploadFile = File(...)):
    if file.content_type not in ALLOW_FILE_TYPE:
        raise AppException(
            message="不支持的文件类型",
            code="FILE_TYPE_NOT_ALLOWD",
            status_code=400,
        )
    
    
