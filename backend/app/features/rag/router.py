from fastapi import APIRouter

rag_router = APIRouter(prefix="/rag", tags=["Rag"])

# 上传文档
@rag_router.post("upload", response_model=None)
async def upload_document(address: str): ...


@rag_router.post("", response_model=None)
async def modify_document(address: str): ...


@rag_router.delete("", response_model=None)
async def delete_document(): ...
