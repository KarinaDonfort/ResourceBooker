from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.dependencies import get_resource_service
from app.schemas.common import Page
from app.schemas.resources import ResourceCreate, ResourceResponse, ResourceUpdate
from app.services.resource_service import ResourceService

router = APIRouter(prefix="/api/v1/resources", tags=["resources"])


@router.post(
    "",
    response_model=ResourceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Створити ресурс",
    description="Створює ресурс і повертає його разом із пов'язаними даними.",
)
def create_resource(
    payload: ResourceCreate,
    service: ResourceService = Depends(get_resource_service),
) -> ResourceResponse:
    return service.create_resource(payload)


@router.get(
    "",
    response_model=Page[ResourceResponse],
    summary="Переглянути ресурси",
    description="Повертає сторінку ресурсів із пошуком, фільтрами та сортуванням.",
)
def list_resources(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    search: str | None = Query(default=None, min_length=1, max_length=255),
    resource_type: str | None = Query(default=None, min_length=1, max_length=100),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    is_active: bool | None = None,
    sort_by: Literal["name", "hourly_price", "created_at"] = "created_at",
    sort_order: Literal["asc", "desc"] = "asc",
    service: ResourceService = Depends(get_resource_service),
) -> Page[ResourceResponse]:
    items, total = service.list_resources(
        limit=limit,
        offset=offset,
        search=search,
        resource_type=resource_type,
        min_price=min_price,
        max_price=max_price,
        is_active=is_active,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.get(
    "/{resource_id}",
    response_model=ResourceResponse,
    summary="Отримати ресурс",
    description="Повертає ресурс із власником і бронюваннями.",
)
def get_resource(
    resource_id: int,
    service: ResourceService = Depends(get_resource_service),
) -> ResourceResponse:
    return service.get_resource(resource_id)


@router.put(
    "/{resource_id}",
    response_model=ResourceResponse,
    summary="Оновити ресурс",
    description="Повністю оновлює поля ресурсу.",
)
def update_resource(
    resource_id: int,
    payload: ResourceUpdate,
    service: ResourceService = Depends(get_resource_service),
) -> ResourceResponse:
    return service.update_resource(resource_id, payload)


@router.delete(
    "/{resource_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити ресурс",
    description="Видаляє ресурс, якщо в нього немає бронювань або відгуків.",
)
def delete_resource(
    resource_id: int,
    service: ResourceService = Depends(get_resource_service),
) -> Response:
    service.delete_resource(resource_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
