from datetime import datetime, timezone

from fastapi import Depends
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.db.session import get_db
from app.features.file.rag.model import Chunk, File


class FileRepository:
    def __init__(self, db: AsyncSession = Depends(get_db)):
        self.db = db

    # 查找某个文件
    async def find_file(self, file_name: str) -> File | None:
        query = select(File).where(File.file_name == file_name)
        res = await self.db.execute(query)
        return res.scalar_one_or_none()

    async def exists_for_user(self, file_id: str, user_id: str) -> bool:
        query = select(File.id).where(File.id == file_id, File.user_id == user_id)
        res = await self.db.execute(query)
        return res.scalar_one_or_none() is not None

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

        await self.db.flush()
        await self.db.refresh(file_metadata)
        await self.db.commit()
        return file_metadata

    # 获取当前用户所有文件
    async def get_all_files(self, user_id: str) -> list[File]:
        query = select(File).where(File.user_id == user_id)
        res = await self.db.execute(query)
        return list(res.scalars().all())

    # 保存分块文本，提交后返回带主键的记录
    async def store_chunks(
        self,
        file: File,
        *,
        chunks: list[tuple[str, int | None]],
    ) -> list[Chunk]:
        records = [
            Chunk(
                file_id=file.id,
                chunk_index=index,
                content=content,
                page_number=page_number,
            )
            for index, (content, page_number) in enumerate(chunks)
        ]
        self.db.add_all(records)
        file.chunk_count = len(records)
        await self.db.commit()
        return records

    # 设置文件状态
    async def set_file_status(self, file_id: str, status: str) -> None:
        await self.db.execute(
            update(File)
            .where(File.id == file_id)
            .values(status=status, updated_at=datetime.now(timezone.utc))
        )
        await self.db.commit()


class ChunkRepository:
    def __init__(self, db: AsyncSession = Depends(get_db)):
        self.db = db

    async def find_chunk(self, chunk_id: str, *, file_id: str | None = None) -> Chunk:
        query = select(Chunk).where(Chunk.id == chunk_id)
        if file_id is not None:
            query = query.where(Chunk.file_id == file_id)
        res = await self.db.execute(query)
        chunk = res.scalar_one_or_none()
        if chunk is None:
            raise AppException(
                message="未找到分块",
                code="CHUNK_NOT_FOUND",
                status_code=404,
            )
        return chunk
