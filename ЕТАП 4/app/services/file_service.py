from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import UploadFile

from app.config import settings
from app.errors import ApiError

SIGNATURES: dict[str, tuple[bytes, str]] = {
    "image/jpeg": (b"\xff\xd8\xff", ".jpg"),
    "image/png": (b"\x89PNG\r\n\x1a\n", ".png"),
    "image/webp": (b"RIFF", ".webp"),
    "application/pdf": (b"%PDF-", ".pdf"),
}


@dataclass(frozen=True)
class StoredFile:
    id: UUID
    path: Path
    content_type: str
    size_bytes: int


class FileService:
    async def save(self, upload: UploadFile) -> StoredFile:
        content = await upload.read(settings.max_upload_size_bytes + 1)
        if not content:
            raise ApiError(400, "Bad Request", "Uploaded file is empty")
        if len(content) > settings.max_upload_size_bytes:
            raise ApiError(
                413, "Content Too Large", "Uploaded file exceeds the size limit"
            )

        detected_type = self._detect_content_type(content)
        if detected_type is None or upload.content_type != detected_type:
            raise ApiError(
                415,
                "Unsupported Media Type",
                "Only valid JPEG, PNG, WebP, or PDF files are accepted",
            )
        if detected_type == "image/webp" and content[8:12] != b"WEBP":
            raise ApiError(
                415,
                "Unsupported Media Type",
                "The uploaded file content does not match its media type",
            )

        file_id = uuid4()
        _, extension = SIGNATURES[detected_type]
        settings.upload_dir.mkdir(parents=True, exist_ok=True)
        path = settings.upload_dir / f"{file_id}{extension}"
        path.write_bytes(content)
        return StoredFile(
            id=file_id,
            path=path,
            content_type=detected_type,
            size_bytes=len(content),
        )

    def find(self, file_id: UUID) -> StoredFile:
        for content_type, (_, extension) in SIGNATURES.items():
            path = settings.upload_dir / f"{file_id}{extension}"
            if path.is_file():
                return StoredFile(
                    id=file_id,
                    path=path,
                    content_type=content_type,
                    size_bytes=path.stat().st_size,
                )
        raise ApiError(404, "Not Found", "File was not found")

    @staticmethod
    def _detect_content_type(content: bytes) -> str | None:
        for content_type, (signature, _) in SIGNATURES.items():
            if content.startswith(signature):
                return content_type
        return None
