import oss2
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.exceptions import AppException


class OSSService:
    def __init__(self) -> None:
        auth = oss2.Auth(
            settings.ALIBABA_CLOUD_ACCESS_KEY_ID,
            settings.ALIBABA_CLOUD_ACCESS_KEY_SECRET,
        )

        self.bucket = oss2.Bucket(
            auth=auth,
            endpoint=settings.ALIYUN_OSS_EN_ENDPOINT,
            bucket_name=settings.ALIYUN_OSS_BUCKET_NAME,
        )

    # 原始对象存储
    async def store_origin_file(self, file, object_name: str):
        """
        file: 文件二进制流\n
        object_name: OSS 对象路径
        """
        try:
            result = await run_in_threadpool(self.bucket.put_object, object_name, file)
        except (oss2.exceptions.OssError, OSError, ValueError) as exc:
            raise AppException("保存原始文件失败", 500) from exc

        return {"object_name": object_name, "status": result.status}

    # 获取文件在oss上的路径
    async def get_file_url(self, object_key: str) -> str:
        return self.bucket.sign_url(
            method="GET",
            key=object_key,
            expires=3600,
            slash_safe=True,
        )

    ## 删除oss上的文件
    async def delete_origin_file(self, object_key: str):
        try:
            await run_in_threadpool(self.bucket.delete_object, object_key)
        except (oss2.exceptions.OssError, OSError, ValueError) as exc:
            raise AppException("删除原始文件失败", 500) from exc
