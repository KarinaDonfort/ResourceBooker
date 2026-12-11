from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.entities import Booking, Resource, Review


class ResourceRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, resource_id: int) -> Resource | None:
        statement = (
            select(Resource)
            .options(
                selectinload(Resource.owner),
                selectinload(Resource.bookings).selectinload(Booking.client),
            )
            .where(Resource.id == resource_id)
        )
        return self.db.scalar(statement)

    def list(
        self,
        *,
        limit: int,
        offset: int,
        search: str | None,
        resource_type: str | None,
        min_price: Decimal | None,
        max_price: Decimal | None,
        is_active: bool | None,
        sort_by: str,
        sort_order: str,
    ) -> tuple[list[Resource], int]:
        filters = []
        if search:
            pattern = f"%{search}%"
            filters.append(
                or_(Resource.name.ilike(pattern), Resource.description.ilike(pattern))
            )
        if resource_type:
            filters.append(Resource.resource_type == resource_type)
        if min_price is not None:
            filters.append(Resource.hourly_price >= min_price)
        if max_price is not None:
            filters.append(Resource.hourly_price <= max_price)
        if is_active is not None:
            filters.append(Resource.is_active.is_(is_active))

        total = (
            self.db.scalar(select(func.count()).select_from(Resource).where(*filters))
            or 0
        )
        sort_column = {
            "name": Resource.name,
            "hourly_price": Resource.hourly_price,
            "created_at": Resource.created_at,
        }[sort_by]
        ordering = sort_column.asc() if sort_order == "asc" else sort_column.desc()
        statement = (
            select(Resource)
            .where(*filters)
            .options(
                selectinload(Resource.owner),
                selectinload(Resource.bookings).selectinload(Booking.client),
            )
            .order_by(ordering, Resource.id.asc())
            .offset(offset)
            .limit(limit)
        )
        return list(self.db.scalars(statement).all()), total

    def add(self, resource: Resource) -> Resource:
        self.db.add(resource)
        self.db.commit()
        result = self.get_by_id(resource.id)
        if result is None:
            raise RuntimeError("Created resource could not be reloaded")
        return result

    def update(self, resource: Resource, values: dict[str, object]) -> Resource:
        for field, value in values.items():
            setattr(resource, field, value)
        self.db.commit()
        result = self.get_by_id(resource.id)
        if result is None:
            raise RuntimeError("Updated resource could not be reloaded")
        return result

    def delete(self, resource: Resource) -> None:
        self.db.delete(resource)
        self.db.commit()

    def has_bookings(self, resource_id: int) -> bool:
        return bool(
            self.db.scalar(
                select(func.count())
                .select_from(Booking)
                .where(Booking.resource_id == resource_id)
            )
        )

    def has_reviews(self, resource_id: int) -> bool:
        return bool(
            self.db.scalar(
                select(func.count())
                .select_from(Review)
                .where(Review.resource_id == resource_id)
            )
        )
