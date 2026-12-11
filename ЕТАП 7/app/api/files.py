from uuid import UUID

from fastapi import APIRouter, Depends, File, UploadFile, status
from fastapi.responses import FileResponse

from app.api.auth_dependencies import require_roles
from app.models.entities import User
from app.schemas.files import FileUploadResponse
from app.services.file_service import FileService

router = APIRouter(prefix="/api/v1/files", tags=["files"])
file_service = FileService()


@router.post(
    "",
    response_model=FileUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Завантажити файл",
    description=(
        "Зберігає JPEG, PNG, WebP або PDF розміром до 5 МБ. "
        "Тип перевіряється за вмістом файлу, а не лише за назвою."
    ),
)
async def upload_file(
    file: UploadFile = File(description="JPEG, PNG, WebP або PDF; до 5 МБ"),
    _: User = Depends(require_roles("manager", "admin")),
) -> FileUploadResponse:
    stored = await file_service.save(file)
    return FileUploadResponse(
        id=str(stored.id),
        filename=file.filename or stored.path.name,
        content_type=stored.content_type,
        size_bytes=stored.size_bytes,
        download_url=f"/api/v1/files/{stored.id}",
    )


@router.get(
    "/{file_id}",
    response_class=FileResponse,
    summary="Завантажити файл за ідентифікатором",
    description="Повертає раніше завантажений файл.",
    responses={
        200: {
            "description": "Файл успішно повернуто.",
            "content": {
                "application/octet-stream": {
                    "schema": {"type": "string", "format": "binary"}
                }
            },
        },
        404: {"description": "Файл не знайдено."},
    },
)
def download_file(file_id: UUID) -> FileResponse:
    stored = file_service.find(file_id)
    return FileResponse(
        path=stored.path,
        media_type=stored.content_type,
        filename=stored.path.name,
    )
