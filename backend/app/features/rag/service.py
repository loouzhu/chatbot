import asyncio
import io
import logging
import zipfile
from shutil import which
from uuid import uuid4

import olefile
import oss2
from fastapi import UploadFile
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from openai import AsyncOpenAI
from qdrant_client import AsyncQdrantClient, models
from qdrant_client.http.exceptions import UnexpectedResponse
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool
from unstructured.cleaners.core import clean
from unstructured.documents.elements import PageBreak, Text
from unstructured.partition.doc import partition_doc
from unstructured.partition.docx import partition_docx
from unstructured.partition.pdf import partition_pdf
from unstructured.partition.text import partition_text

from app.core.config import settings
from app.core.exceptions import AppException
from app.db.session import SessionLocal
from app.features.rag.model import Chunk, File
from app.features.rag.repository import FileRepository
from app.features.rag.schema import FileResponse, FileType, ParsedPage

MAX_FILE_SIZE = 5 * 1024 * 1024
COLLECTION_NAME = "knowledge_chunks"
EMBEDDING_MODEL = "qwen3.7-text-embedding"
VECTOR_DIMENSION = 1024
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
        file: 文件二进制流
        object_name: OSS 对象路径
        """
        try:
            result = await run_in_threadpool(self.bucket.put_object, object_name, file)
        except (oss2.exceptions.OssError, OSError, ValueError) as exc:
            raise AppException(
                message="保存原始文件失败",
                code="FILE_STORAGE_FAILED",
            ) from exc

        return {"object_name": object_name, "status": result.status}

    # 获取文件在oss上的路径
    async def get_file_url(self, object_key: str) -> str:
        return self.bucket.sign_url(
            method="GET",
            key=object_key,
            expires=3600,
            slash_safe=True,
        )


class QDrantService:
    def __init__(self) -> None:
        self.qdrant_client = AsyncQdrantClient(
            url=settings.QDRANT_CLUSTER_ENDPOINT,
            api_key=settings.QDRANT_API_KEY,
            check_compatibility=False,
        )

    async def close(self) -> None:
        await self.qdrant_client.close()

    # 初始化集合
    async def ensure_collection(self) -> None:
        if await self.qdrant_client.collection_exists(collection_name=COLLECTION_NAME):
            return

        try:
            await self.qdrant_client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=models.VectorParams(
                    size=VECTOR_DIMENSION,
                    distance=models.Distance.COSINE,
                ),
            )
        except UnexpectedResponse:
            # 并发上传时，另一个请求可能已创建集合。
            if not await self.qdrant_client.collection_exists(COLLECTION_NAME):
                raise

    # 将向量存进Qdrant
    async def store_vectors(
        self,
        chunks: list[Chunk],
        vectors: list[list[float]],
    ) -> None:
        points = []
        for chunk, vector in zip(chunks, vectors, strict=True):
            points.append(
                models.PointStruct(
                    id=chunk.id,
                    vector=vector,
                    payload={
                        "chunk_id": chunk.id,
                        "file_id": chunk.file_id,
                        "page": chunk.page_number,
                    },
                )
            )
        await self.qdrant_client.upsert(
            collection_name=COLLECTION_NAME,
            points=points,
            wait=True,
        )

    # 删除某个文件的所有向量
    async def delete_file_vectors(self, file_id: str) -> None:
        await self.qdrant_client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=models.Filter(
                must=[
                    models.FieldCondition(
                        key="file_id", match=models.MatchValue(value=file_id)
                    )
                ],
            ),
            wait=True,
        )

    # 检索向量
    async def search_vectors(
        self, query_vector: list[float]
    ) -> list[models.ScoredPoint]:
        result = await self.qdrant_client.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector,
            limit=5,
            with_payload=True,
        )
        return result.points


# 文件上传
async def upload(
    file: UploadFile,
    db: AsyncSession,
    *,
    user_id: str,
    oss_service: OSSService,
    qdrant_service: QDrantService,
) -> FileResponse:
    repository = FileRepository(db)
    origin_name = file.filename if file.filename is not None else "file"
    file_type = await get_file_type(file)
    object_name = f"knowledge-base/{origin_name}-{uuid4()}.{file_type}"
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
        pages = await file_parse(file, FileType(file_type))
        documents = await run_in_threadpool(divide_content, file_id, pages)
        if not documents:
            raise AppException(
                status_code=422,
                message="文件没有可用于索引的文本",
                code="NO_INDEXABLE_TEXT",
            )

        chunks = await repository.store_chunks(
            file_metadata,
            chunks=[(doc.page_content, doc.metadata["page"]) for doc in documents],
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

    return to_file_response(file_metadata)


# 文件解析与数据清洗
async def file_parse(file: UploadFile, type: FileType) -> list[ParsedPage]:
    try:
        file_type = FileType(type)
    except ValueError as exc:
        raise AppException(
            status_code=400,
            message="不支持的文件类型",
            code="FILE_TYPE_ERROR",
        ) from exc
    content = await _read_upload(file)
    return await run_in_threadpool(_parse_document, content, file_type)


# 获取知识库文件
async def get_knowledge_base_files(
    user_id: str, db: AsyncSession
) -> list[FileResponse]:
    repository = FileRepository(db)
    files = await repository.get_all_files(user_id=user_id)
    return [to_file_response(file) for file in files]


async def can_access_file(file_id: str, user_id: str) -> bool:
    async with SessionLocal() as db:
        return await FileRepository(db).exists_for_user(file_id, user_id)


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
        raise AppException(
            message="向量服务返回的数据不完整", code="INVALID_EMBEDDING_DATA"
        )
    return [item.embedding for item in items]


# 阅读上传的文件(目前只允许读小文件)
async def _read_upload(
    file: UploadFile, *, rewind: bool = False, size: int = -1
) -> bytes:
    try:
        await file.seek(0)
        content = await file.read(size)
        if rewind:
            await file.seek(0)
        return content
    except (OSError, ValueError) as exc:
        raise AppException(
            message="读取上传文件失败",
            code="FILE_READ_FAILED",
        ) from exc


# 获取文件类型
async def get_file_type(file: UploadFile):
    content = await _read_upload(file, rewind=True, size=MAX_FILE_SIZE + 1)
    try:
        if len(content) > MAX_FILE_SIZE:
            raise AppException(
                status_code=400,
                message=f"文件不能超过{MAX_FILE_SIZE / 1024 / 1024}MB",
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

    except UnicodeDecodeError as exc:
        raise AppException(
            status_code=400,
            message="不支持的文本编码",
            code="ENCODE_NOT_SUPPORT",
        ) from exc


# 文件内容解析
def _parse_document(content: bytes, file_type: FileType) -> list[ParsedPage]:
    if file_type == FileType.DOC and which("soffice") is None:
        raise AppException(
            message="未找到 LibreOffice 转换程序",
            code="WORD_CONVERTER_UNAVAILABLE",
        )

    try:
        with io.BytesIO(content) as file:
            match file_type:
                case FileType.PDF:
                    elements = partition_pdf(
                        file=file, strategy="fast", include_page_breaks=True
                    )
                case FileType.DOC:
                    elements = partition_doc(file=file, include_page_breaks=False)
                case FileType.DOCX:
                    elements = partition_docx(file=file, include_page_breaks=False)
                case FileType.TXT:
                    elements = partition_text(file=file, encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise AppException(
            status_code=400,
            message="不支持的文本编码",
            code="ENCODE_NOT_SUPPORT",
        ) from exc
    except Exception as exc:
        raise AppException(
            message=f"解析 {file_type.value.upper()} 失败",
            code=f"{file_type.value.upper()}_PARSE_FAILED",
        ) from exc

    if file_type == FileType.PDF and not elements:
        raise AppException(message="解析 PDF 失败", code="PDF_PARSE_FAILED")

    pages: dict[int | None, list[str]] = {}
    pdf_page = 1
    for element in elements:
        if file_type == FileType.PDF and isinstance(element, PageBreak):
            pages.setdefault(pdf_page, [])
            pdf_page += 1
        elif isinstance(element, Text):
            text = clean(element.text, extra_whitespace=True)
            if text:
                pages.setdefault(element.metadata.page_number, []).append(text)

    return [
        ParsedPage(page=page, content="\n".join(texts)) for page, texts in pages.items()
    ]


# 文件内容分块
def divide_content(file_id: str, pages: list[ParsedPage]):
    docs = [
        Document(
            page_content=page.content,
            metadata={
                "file_id": file_id,
                "page": page.page,
            },
        )
        for page in pages
    ]
    chunks = splitter.split_documents(docs)
    return chunks


# 文件类型判断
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


def to_file_response(file: File) -> FileResponse:
    return FileResponse(
        id=file.id,
        file_name=file.file_name,
        updated_at=file.updated_at,
    )
