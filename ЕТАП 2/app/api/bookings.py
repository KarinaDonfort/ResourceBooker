from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.dependencies import get_booking_service
from app.schemas.bookings import (
    BookingCreate,
    BookingResponse,
    BookingStatus,
    BookingUpdate,
)
from app.schemas.common import Page
from app.services.booking_service import BookingService

router = APIRouter(prefix="/api/v1/bookings", tags=["bookings"])


@router.post("", response_model=BookingResponse, status_code=status.HTTP_201_CREATED)
def create_booking(
    payload: BookingCreate,
    service: BookingService = Depends(get_booking_service),
) -> BookingResponse:
    return service.create_booking(payload)


@router.get("", response_model=Page[BookingResponse])
def list_bookings(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    resource_id: int | None = Query(default=None, gt=0),
    client_id: int | None = Query(default=None, gt=0),
    booking_status: BookingStatus | None = Query(default=None, alias="status"),
    sort_by: Literal["start_at", "created_at", "status"] = "start_at",
    sort_order: Literal["asc", "desc"] = "asc",
    service: BookingService = Depends(get_booking_service),
) -> Page[BookingResponse]:
    items, total = service.list_bookings(
        limit=limit,
        offset=offset,
        resource_id=resource_id,
        client_id=client_id,
        status=booking_status,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.get("/{booking_id}", response_model=BookingResponse)
def get_booking(
    booking_id: int,
    service: BookingService = Depends(get_booking_service),
) -> BookingResponse:
    return service.get_booking(booking_id)


@router.put("/{booking_id}", response_model=BookingResponse)
def update_booking(
    booking_id: int,
    payload: BookingUpdate,
    service: BookingService = Depends(get_booking_service),
) -> BookingResponse:
    return service.update_booking(booking_id, payload)


@router.delete("/{booking_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_booking(
    booking_id: int,
    service: BookingService = Depends(get_booking_service),
) -> Response:
    service.delete_booking(booking_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
