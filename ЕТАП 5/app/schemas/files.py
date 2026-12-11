from pydantic import BaseModel


class FileUploadResponse(BaseModel):
    id: str
    filename: str
    content_type: str
    size_bytes: int
    download_url: str
