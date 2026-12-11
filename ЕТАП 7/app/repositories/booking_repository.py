from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.entities import Booking, Resource


class BookingRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, booking_id: int) -> Booking | None:
        statement = (
            select(Booking)
            .options(
                joinedload(Booking.resource),
                joinedload(Booking.client),
            )
            .where(Booking.id == booking_id)
        )
        return self.db.scalar(statement)

    def list(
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
        filters = []
        if resource_id is not None:
            filters.append(Booking.resource_id == resource_id)
        if client_id is not None:
            filters.append(Booking.client_id == client_id)
        if owner_id is not None:
            filters.append(Booking.resource.has(Resource.owner_id == owner_id))
        if status is not None:
            filters.append(Booking.status == status)

        total = (
            self.db.scalar(select(func.count()).select_from(Booking).where(*filters))
            or 0
        )
        sort_column = {
            "start_at": Booking.start_at,
            "created_at": Booking.created_at,
            "status": Booking.status,
        }[sort_by]
        ordering = sort_column.asc() if sort_order == "asc" else sort_column.desc()
        ordering_by = [ordering]
        if sort_by == "start_at":
            ordering_by.append(Booking.id.asc())
        statement = (
            select(Booking)
            .where(*filters)
            .options(
                joinedload(Booking.resource),
                joinedload(Booking.client),
            )
            .order_by(*ordering_by)
            .offset(offset)
            .limit(limit)
        )
        return list(self.db.scalars(statement).all()), total

    def add(self, booking: Booking) -> Booking:
        self.db.add(booking)
        self.db.commit()
        result = self.get_by_id(booking.id)
        if result is None:
            raise RuntimeError("Created booking could not be reloaded")
        return result

    def update(self, booking: Booking, values: dict[str, object]) -> Booking:
        for field, value in values.items():
            setattr(booking, field, value)
        self.db.commit()
        result = self.get_by_id(booking.id)
        if result is None:
            raise RuntimeError("Updated booking could not be reloaded")
        return result

    def delete(self, booking: Booking) -> None:
        self.db.delete(booking)
        self.db.commit()
