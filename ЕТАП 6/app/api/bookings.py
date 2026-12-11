from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.auth_dependencies import get_current_user, require_roles
from app.api.authorization import require_booking_access
from app.api.dependencies import get_booking_service
from app.errors import ApiError
from app.models.entities import User
from app.schemas.bookings import (
    BookingCreate,
    BookingResponse,
    BookingStatus,
    BookingUpdate,
)
from app.schemas.common import Page
from app.services.booking_service import BookingService

router = APIRouter(prefix="/api/v1/bookings", tags=["bookings"])


@router.post(
    "",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Створити бронювання",
    description="Створює бронювання та повертає пов'язані ресурс і клієнта.",
)
def create_booking(
    payload: BookingCreate,
    service: BookingService = Depends(get_booking_service),
    user: User = Depends(require_roles("client", "admin")),
) -> BookingResponse:
    if user.role == "client":
        payload = payload.model_copy(update={"client_id": user.id})
    return service.create_booking(payload)


@router.get(
    "",
    response_model=Page[BookingResponse],
    summary="Переглянути бронювання",
    description="Повертає сторінку бронювань із фільтрами та сортуванням.",
)
def list_bookings(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    resource_id: int | None = Query(default=None, gt=0),
    client_id: int | None = Query(default=None, gt=0),
    booking_status: BookingStatus | None = Query(default=None, alias="status"),
    sort_by: Literal["start_at", "created_at", "status"] = "start_at",
    sort_order: Literal["asc", "desc"] = "asc",
    service: BookingService = Depends(get_booking_service),
    user: User = Depends(get_current_user),
) -> Page[BookingResponse]:
    if user.role == "client":
        if client_id is not None and client_id != user.id:
            raise ApiError(403, "Forbidden", "You can only view your own bookings")
        client_id = user.id
    owner_id = user.id if user.role == "manager" else None
    items, total = service.list_bookings(
        limit=limit,
        offset=offset,
        resource_id=resource_id,
        client_id=client_id,
        owner_id=owner_id,
        status=booking_status,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.get(
    "/{booking_id}",
    response_model=BookingResponse,
    summary="Отримати бронювання",
    description="Повертає бронювання разом із ресурсом і клієнтом.",
)
def get_booking(
    booking_id: int,
    service: BookingService = Depends(get_booking_service),
    user: User = Depends(get_current_user),
) -> BookingResponse:
    booking = service.get_booking(booking_id)
    require_booking_access(booking, user)
    return booking


@router.put(
    "/{booking_id}",
    response_model=BookingResponse,
    summary="Оновити бронювання",
    description="Повністю оновлює період, статус і пов'язані записи.",
)
def update_booking(
    booking_id: int,
    payload: BookingUpdate,
    service: BookingService = Depends(get_booking_service),
    user: User = Depends(get_current_user),
) -> BookingResponse:
    booking = service.get_booking(booking_id)
    require_booking_access(booking, user)
    if user.role != "admin":
        unchanged = (
            payload.resource_id == booking.resource_id
            and payload.client_id == booking.client_id
            and payload.start_at == booking.start_at
            and payload.end_at == booking.end_at
        )
        permitted_statuses = (
            {"cancelled"}
            if user.role == "client"
            else {
                "confirmed",
                "cancelled",
            }
        )
        if not unchanged or payload.status not in permitted_statuses:
            raise ApiError(403, "Forbidden", "You cannot make this booking change")
    return service.update_booking(booking_id, payload)


@router.delete(
    "/{booking_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити бронювання",
    description="Видаляє бронювання за ідентифікатором.",
)
def delete_booking(
    booking_id: int,
    service: BookingService = Depends(get_booking_service),
    user: User = Depends(require_roles("manager", "admin")),
) -> Response:
    booking = service.get_booking(booking_id)
    require_booking_access(booking, user)
    service.delete_booking(booking_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
