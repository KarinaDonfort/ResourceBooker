from app.models.entities import Resource
from app.repositories.resource_repository import ResourceRepository


class ResourceService:
    def __init__(self, repository: ResourceRepository) -> None:
        self.repository = repository

    def get_resource(self, resource_id: int) -> Resource | None:
        return self.repository.get_by_id(resource_id)

    def list_active_resources(self) -> list[Resource]:
        return self.repository.list_active()

    def create_resource(self, resource: Resource) -> Resource:
        if resource.hourly_price < 0:
            raise ValueError("hourly_price must not be negative")
        if not resource.name.strip():
            raise ValueError("name must not be empty")
        return self.repository.add(resource)
