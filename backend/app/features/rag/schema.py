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
