import asyncio
import logging
from uuid import uuid4

from fastapi import UploadFile
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from openai import AsyncOpenAI
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.exceptions import AppException
from app.db.session import SessionLocal
from app.features.file.file import file_parse, get_file_type
from app.features.file.knowledge_base.model import File
from app.features.file.knowledge_base.qdrant import VECTOR_DIMENSION, QDrantService
from app.features.file.knowledge_base.repository import KnowledgeBaseFileRepository
from app.features.file.knowledge_base.schema import FileResponse
from app.features.file.oss import OSSService
from app.features.file.schema import ParsedPage

MAX_FILE_SIZE = 5 * 1024 * 1024
EMBEDDING_MODEL = "qwen3.7-text-embedding"
EMBEDDING_BATCH_SIZE = 10

logger = logging.getLogger(__name__)

embedding_client = AsyncOpenAI(
    api_key=settings.ALIYUN_CLOUD_EMBEDDING_API_KEY,
    base_url=settings.ALIYUN_CLOUD_EMBEDDING_BASE_URL,
)

splitter = RecursiveCharacterTextSplitter(
    chunk_size=100,
    chunk_overlap=10,
    add_start_index=True,
)


# 文件上传
async def upload(
    file: UploadFile,
    db: AsyncSession,
    *,
    user_id: str,
    oss_service: OSSService,
    qdrant_service: QDrantService,
) -> FileResponse:
    repository = KnowledgeBaseFileRepository(db)
    origin_name = file.filename if file.filename is not None else "file"
    file_type = await get_file_type(file, max_size=MAX_FILE_SIZE)
    object_name = f"knowledge-base/{origin_name}-{uuid4()}.{file_type.value}"
    file_info = await oss_service.store_origin_file(file.file, object_name)
    file_url = await oss_service.get_file_url(object_key=file_info["object_name"])
    file_metadata = await repository.store_file_metadata(
        file_name=object_name,
        file_url=file_url,
        user_id=user_id,
    )
    file_id = file_metadata.id
    vector_write_started = False
    try:
        pages = await file_parse(file, file_type, max_size=MAX_FILE_SIZE)
        file_chunks = await run_in_threadpool(divide_content, file_id, pages)
        if not file_chunks:
            raise AppException("文件没有可用于索引的文本", 422)

        chunks = await repository.store_chunks(
            file_metadata,
            chunks=[
                (file_chunk.page_content, file_chunk.metadata["page"])
                for file_chunk in file_chunks
            ],
        )
        await qdrant_service.ensure_collection()
        for start in range(0, len(chunks), EMBEDDING_BATCH_SIZE):
            batch = chunks[start : start + EMBEDDING_BATCH_SIZE]
            vectors = await content_embedding([chunk.content for chunk in batch])
            vector_write_started = True
            await qdrant_service.store_vectors(batch, vectors)
        await repository.set_file_status(file_id, "completed")
    except (Exception, asyncio.CancelledError):
        try:
            await db.rollback()
            await repository.set_file_status(file_id, "failed")
        except Exception:
            logger.exception("更新文件 %s 的失败状态时出错", file_id)
        if vector_write_started:
            try:
                await qdrant_service.delete_file_vectors(file_id)
            except Exception:
                logger.exception("清理文件 %s 的 Qdrant 向量时出错", file_id)
        raise

    return to_file_response(file_metadata, file_url=file_url)


# 获取知识库文件
async def get_knowledge_base_files(
    user_id: str, db: AsyncSession
) -> list[FileResponse]:
    repository = KnowledgeBaseFileRepository(db)
    files = await repository.get_all_files(user_id=user_id)
    if not files:
        return []

    oss_service = OSSService()
    return [
        to_file_response(
            file, file_url=await oss_service.get_file_url(object_key=file.file_name)
        )
        for file in files
    ]


async def can_access_knowledge_base_file(file_id: str, user_id: str) -> bool:
    async with SessionLocal() as db:
        return await KnowledgeBaseFileRepository(db).exists_for_user(file_id, user_id)


# 内容 embedding(兼容处理单句和多句列表)
async def content_embedding(text: str | list[str]) -> list[list[float]]:
    response = await embedding_client.embeddings.create(
        model=EMBEDDING_MODEL,
        input=text,
        dimensions=VECTOR_DIMENSION,
    )
    items = sorted(response.data, key=lambda item: item.index)
    expected_count = 1 if isinstance(text, str) else len(text)
    if len(items) != expected_count or any(
        item.index != index or len(item.embedding) != VECTOR_DIMENSION
        for index, item in enumerate(items)
    ):
        raise AppException("向量服务返回的数据不完整", 500)
    return [item.embedding for item in items]


# 文件内容分块
def divide_content(file_id: str, pages: list[ParsedPage]):
    file_pages = [
        Document(
            page_content=page.content,
            metadata={
                "file_id": file_id,
                "page": page.page,
            },
        )
        for page in pages
    ]
    chunks = splitter.split_documents(file_pages)
    return chunks


def to_file_response(file: File, *, file_url: str) -> FileResponse:
    return FileResponse(
        id=file.id,
        file_name=file.file_name,
        file_url=file_url,
        updated_at=file.updated_at,
    )
