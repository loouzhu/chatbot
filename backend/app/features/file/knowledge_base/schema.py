from datetime import datetime

from pydantic import BaseModel


class FileResponse(BaseModel):
    id: str
    file_name: str
    updated_at: datetime
