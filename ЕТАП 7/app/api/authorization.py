from app.errors import ApiError
from app.models.entities import Booking, Resource, User


def require_resource_access(resource: Resource, user: User) -> None:
    if user.role != "admin" and resource.owner_id != user.id:
        raise ApiError(403, "Forbidden", "You cannot manage another user's resource")


def require_booking_access(booking: Booking, user: User) -> None:
    if user.role == "admin":
        return
    if user.role == "client" and booking.client_id == user.id:
        return
    if (
        user.role == "manager"
        and booking.resource is not None
        and booking.resource.owner_id == user.id
    ):
        return
    raise ApiError(403, "Forbidden", "You cannot access this booking")
