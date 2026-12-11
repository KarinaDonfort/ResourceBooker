from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.api.auth_dependencies import get_current_user
from app.api.authorization import require_booking_access
from app.api.dependencies import (
    get_booking_service,
    get_notification_task_manager,
)
from app.errors import ApiError
from app.models.entities import User
from app.schemas.background_tasks import BackgroundTaskResponse
from app.services.booking_service import BookingService
from app.services.notification_tasks import NotificationTaskManager

router = APIRouter(prefix="/api/v1", tags=["background tasks"])


@router.post(
    "/bookings/{booking_id}/reminders",
    response_model=BackgroundTaskResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Запланувати нагадування про бронювання",
    description=(
        "Ставить підготовку нагадування у локальну фонову чергу й одразу "
        "повертає ідентифікатор задачі."
    ),
)
async def schedule_booking_reminder(
    booking_id: int,
    bookings: BookingService = Depends(get_booking_service),
    tasks: NotificationTaskManager = Depends(get_notification_task_manager),
    user: User = Depends(get_current_user),
) -> BackgroundTaskResponse:
    booking = bookings.get_booking(booking_id)
    require_booking_access(booking, user)
    if booking.resource is None:
        raise ApiError(404, "Not Found", "Booking resource was not found")
    try:
        return await tasks.enqueue_reminder(
            booking_id=booking.id,
            starts_at=booking.start_at.isoformat(),
            resource_name=booking.resource.name,
        )
    except RuntimeError as exc:
        raise ApiError(503, "Service Unavailable", str(exc)) from exc


@router.get(
    "/tasks/{task_id}",
    response_model=BackgroundTaskResponse,
    summary="Перевірити фонову задачу",
    description="Повертає поточний стан задачі підготовки нагадування.",
)
def get_background_task(
    task_id: UUID,
    tasks: NotificationTaskManager = Depends(get_notification_task_manager),
    _: User = Depends(get_current_user),
) -> BackgroundTaskResponse:
    task = tasks.get_task(task_id)
    if task is None:
        raise ApiError(404, "Not Found", "Background task was not found")
    return task
