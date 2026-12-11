from sqlalchemy.orm import Session

from app.models.entities import Resource


class ResourceRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, resource_id: int) -> Resource | None:
        return self.db.get(Resource, resource_id)

    def list_active(self) -> list[Resource]:
        return self.db.query(Resource).filter(Resource.is_active.is_(True)).all()

    def add(self, resource: Resource) -> Resource:
        self.db.add(resource)
        self.db.commit()
        self.db.refresh(resource)
        return resource
