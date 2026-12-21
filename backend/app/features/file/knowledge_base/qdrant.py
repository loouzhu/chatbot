from qdrant_client import AsyncQdrantClient, models
from qdrant_client.http.exceptions import UnexpectedResponse

from app.core.config import settings
from app.features.file.knowledge_base.model import Chunk

COLLECTION_NAME = "knowledge_chunks"
VECTOR_DIMENSION = 1024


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
                        "knowledge_base_id": chunk.knowledge_base_id,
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
