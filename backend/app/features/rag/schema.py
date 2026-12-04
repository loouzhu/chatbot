from datetime import datetime
from enum import Enum

from pydantic import BaseModel


class FileType(str, Enum):
    PDF = "pdf"
    DOC = "doc"
    DOCX = "docx"
    TXT = "txt"


class ParsedPage(BaseModel):
    page: int | None = None
    content: str


class FileResponse(BaseModel):
    id: str
    file_name: str
    updated_at: datetime
