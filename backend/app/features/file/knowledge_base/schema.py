from datetime import datetime

from pydantic import BaseModel


class FileResponse(BaseModel):
    id: str
    file_name: str
    file_url: str
    updated_at: datetime
