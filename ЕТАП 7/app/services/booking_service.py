from app.errors import ApiError
from app.models.entities import Booking
from app.repositories.booking_repository import BookingRepository
from app.repositories.resource_repository import ResourceRepository
from app.repositories.user_repository import UserRepository
from app.schemas.bookings import BookingCreate, BookingUpdate


class BookingService:
    def __init__(
        self,
        repository: BookingRepository,
        resources: ResourceRepository,
        users: UserRepository,
    ) -> None:
        self.repository = repository
        self.resources = resources
        self.users = users

    def create_booking(self, data: BookingCreate) -> Booking:
        self._ensure_references_exist(data.resource_id, data.client_id)
        return self.repository.add(Booking(**data.model_dump()))

    def get_booking(self, booking_id: int) -> Booking:
        booking = self.repository.get_by_id(booking_id)
        if booking is None:
            raise ApiError(404, "Not Found", "Booking was not found")
        return booking

    def list_bookings(
        self,
        *,
        limit: int,
        offset: int,
        resource_id: int | None,
        client_id: int | None,
        owner_id: int | None,
        status: str | None,
        sort_by: str,
        sort_order: str,
    ) -> tuple[list[Booking], int]:
        return self.repository.list(
            limit=limit,
            offset=offset,
            resource_id=resource_id,
            client_id=client_id,
            owner_id=owner_id,
            status=status,
            sort_by=sort_by,
            sort_order=sort_order,
        )

    def update_booking(self, booking_id: int, data: BookingUpdate) -> Booking:
        booking = self.get_booking(booking_id)
        self._ensure_references_exist(data.resource_id, data.client_id)
        return self.repository.update(booking, data.model_dump())

    def delete_booking(self, booking_id: int) -> None:
        booking = self.get_booking(booking_id)
        self.repository.delete(booking)

    def _ensure_references_exist(self, resource_id: int, client_id: int) -> None:
        if self.resources.get_by_id(resource_id) is None:
            raise ApiError(404, "Not Found", "Booking resource was not found")
        if self.users.get_by_id(client_id) is None:
            raise ApiError(404, "Not Found", "Booking client was not found")
