import oss2

from app.core.config import settings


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

    # 文档上传
    async def upload_document(
        self,
    ): ...

    # 原始对象存储
    async def store_origin_document(
        self,
    ): ...

    # 文档解析与数据清洗
    async def document_process(
        self,
    ): ...

    # 文档内容embedding
    async def document_embedding(
        self,
    ): ...
