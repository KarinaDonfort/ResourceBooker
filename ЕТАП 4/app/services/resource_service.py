from decimal import Decimal

from app.errors import ApiError
from app.models.entities import Resource
from app.repositories.resource_repository import ResourceRepository
from app.repositories.user_repository import UserRepository
from app.schemas.resources import ResourceCreate, ResourceUpdate


class ResourceService:
    def __init__(
        self,
        repository: ResourceRepository,
        users: UserRepository,
    ) -> None:
        self.repository = repository
        self.users = users

    def create_resource(self, data: ResourceCreate) -> Resource:
        self._ensure_owner_exists(data.owner_id)
        return self.repository.add(Resource(**data.model_dump()))

    def get_resource(self, resource_id: int) -> Resource:
        resource = self.repository.get_by_id(resource_id)
        if resource is None:
            raise ApiError(404, "Not Found", "Resource was not found")
        return resource

    def list_resources(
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
        if min_price is not None and max_price is not None and min_price > max_price:
            raise ApiError(
                422,
                "Unprocessable Entity",
                "min_price must not be greater than max_price",
            )
        return self.repository.list(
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

    def update_resource(self, resource_id: int, data: ResourceUpdate) -> Resource:
        resource = self.get_resource(resource_id)
        self._ensure_owner_exists(data.owner_id)
        return self.repository.update(resource, data.model_dump())

    def delete_resource(self, resource_id: int) -> None:
        resource = self.get_resource(resource_id)
        if self.repository.has_bookings(resource_id):
            raise ApiError(
                409, "Conflict", "A resource with bookings cannot be deleted"
            )
        if self.repository.has_reviews(resource_id):
            raise ApiError(409, "Conflict", "A resource with reviews cannot be deleted")
        self.repository.delete(resource)

    def _ensure_owner_exists(self, owner_id: int) -> None:
        if self.users.get_by_id(owner_id) is None:
            raise ApiError(404, "Not Found", "Resource owner was not found")
