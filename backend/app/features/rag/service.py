import io
import zipfile
from uuid import uuid4

import olefile
import oss2
from fastapi import File, UploadFile
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.exceptions import AppException

MAX_FILE_SIZE = 10 * 1024 * 1024


class OSSService:
    def __init__(self) -> None:
        auth = oss2.Auth(
            settings.ALIBABA_CLOUD_ACCESS_KEY_ID,
            settings.ALIBABA_CLOUD_ACCESS_KEY_SECRET,
        )

        self.bucket = oss2.Bucket(
            auth,
            settings.OSS_ENDPOINT,
            settings.OSS_BUCKET_NAME,
        )

    # 原始对象存储
    async def store_origin_file(self, file, object_name: str):
        """
        file: 文件二进制流
        object_name: OSS 对象路径
        """
        result = self.bucket.put_object(object_name, file)

        return {"object_name": object_name, "status": result.status}

    # 文件上传
    async def upload(
        self,
        file: UploadFile = File(...),
    ):
        type = await get_file_type(file)
        object_name = f"knowledge-base/{uuid4()}.{type}"
        result = await run_in_threadpool(
            self.store_origin_file,
            file.file,
            object_name,
        )
        return result

    # 文件解析与数据清洗
    async def file_process(
        self,
        file=UploadFile,
    ): ...

    # 文件内容 embedding
    async def file_embedding(
        self,
    ): ...


async def get_file_type(file: UploadFile):
    await file.seek(0)
    try:
        content = await file.read()
        await file.seek(0)
        if len(content) > MAX_FILE_SIZE:
            raise AppException(
                status_code=400,
                message=f"文件不能超过{MAX_FILE_SIZE}MB",
                code="FILE_SIZE_ERROR",
            )
        # 判断 pdf
        if content.startswith(b"%PDF-"):
            return "pdf"

        if is_docx(content):
            return "docx"

        if is_doc(content):
            return "doc"

        if is_txt(content):
            return "txt"

        raise AppException(
            status_code=400,
            message="不支持的文件类型",
            code="FILE_TYPE_ERROR",
        )

    except UnicodeDecodeError:
        raise AppException(
            status_code=400,
            message="不支持的文本编码",
            code="ENCODE_NOT_SUPPORT",
        )


def is_docx(content: bytes) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            names = z.namelist()
            return "[Content_Types].xml" in names and "word/document.xml" in names
    except (zipfile.BadZipFile, OSError):
        return False


def is_doc(content: bytes) -> bool:
    if not olefile.isOleFile(data=content):
        return False

    try:
        with olefile.OleFileIO(
            io.BytesIO(content), raise_defects=olefile.DEFECT_INCORRECT
        ) as ole:
            if not ole.exists("WordDocument"):
                return False
            with ole.openstream("WordDocument") as word:
                # Word 97–2003 文件信息块以小端序标识 0xA5EC 开头。
                return word.read(2) == b"\xec\xa5"
    except (OSError, ValueError):
        return False


def is_txt(content: bytes) -> bool:
    try:
        content.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def upload_file(self, file, object_name: str):
    """
    file: 文件二进制流
    object_name: OSS 对象路径
    """
    result = self.bucket.put_object(object_name, file)

    return {"object_name": object_name, "status": result.status}
