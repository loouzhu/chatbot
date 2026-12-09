from datetime import datetime, timezone

from fastapi import Depends
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.db.session import get_db
from app.features.rag.model import Chunk, File
from app.features.rag.schema import ParsedPage


class FileRepository:
    def __init__(self, db: AsyncSession = Depends(get_db)):
        self.db = db

    # 查找某个文件
    async def find_file(self, file_name: str) -> File | None:
        query = select(File).where(File.file_name == file_name)
        res = await self.db.execute(query)
        return res.scalar_one_or_none()

    # 存储文件元数据
    async def store_file_metadata(
        self, file_url: str, file_name: str, *, user_id: str | None = None
    ) -> File:
        file_metadata = await self.find_file(file_name)
        if file_metadata is None:
            if user_id is None:
                raise AppException(
                    message="新文件必须提供用户标识",
                    code="USER_ID_REQUIRED",
                    status_code=422,
                )
            file_metadata = File(
                user_id=user_id,
                file_name=file_name,
                file_url=file_url,
                status="pending",
            )
            self.db.add(file_metadata)
        else:
            if user_id is not None and file_metadata.user_id != user_id:
                raise AppException(
                    message="文件名已存在",
                    code="FILE_NAME_CONFLICT",
                    status_code=409,
                )
            file_metadata.file_url = file_url
            file_metadata.status = "pending"
            file_metadata.updated_at = datetime.now(timezone.utc)

        await self.db.commit()
        await self.db.refresh(file_metadata)
        return file_metadata

    # 获取当前用户所有文件
    async def get_all_files(self, user_id: str) -> list[File]:
        query = select(File).where(File.user_id == user_id)
        res = await self.db.execute(query)
        return list(res.scalars().all())

    # 存储向量化后的数据
    async def store_embedding_data(
        self,
        user_id: str,
        file_id: str,
        embedding_content: list[list[float]],
        *,
        chunks: list[ParsedPage],
    ) -> None:
        """将文件中的数据块替换为按位置配对的文本和向量。"""
        if (
            not chunks
            or len(chunks) != len(embedding_content)
            or not all(embedding_content)
        ):
            raise AppException(
                message="分块和向量必须非空且数量一致",
                code="INVALID_EMBEDDING_DATA",
                status_code=422,
            )

        try:
            owned_file_id = await self.db.scalar(
                select(File.id)
                .where(File.id == file_id, File.user_id == user_id)
                .with_for_update()
            )
            if owned_file_id is None:
                raise AppException(
                    message="文件不存在",
                    code="FILE_NOT_FOUND",
                    status_code=404,
                )

            await self.db.execute(delete(Chunk).where(Chunk.file_id == owned_file_id))
            self.db.add_all(
                [
                    Chunk(
                        file_id=owned_file_id,
                        chunk_index=index,
                        content=chunk.content,
                        page_number=chunk.page,
                        embedding=embedding,
                    )
                    for index, (chunk, embedding) in enumerate(
                        zip(chunks, embedding_content, strict=True)
                    )
                ]
            )
            await self.db.execute(
                update(File)
                .where(File.id == owned_file_id)
                .values(chunk_count=len(chunks))
            )
            await self.db.commit()
        except Exception:
            await self.db.rollback()
            raise
