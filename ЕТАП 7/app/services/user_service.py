from app.errors import ApiError
from app.models.entities import User
from app.repositories.user_repository import UserRepository
from app.schemas.users import UserCreate


class UserService:
    def __init__(self, repository: UserRepository) -> None:
        self.repository = repository

    def create_user(self, data: UserCreate) -> User:
        if self.repository.get_by_email(data.email) is not None:
            raise ApiError(409, "Conflict", "A user with this email already exists")
        return self.repository.add(User(**data.model_dump()))

    def get_user(self, user_id: int) -> User:
        user = self.repository.get_by_id(user_id)
        if user is None:
            raise ApiError(404, "Not Found", "User was not found")
        return user

    def update_role(self, user_id: int, role: str) -> User:
        user = self.get_user(user_id)
        return self.repository.update_role(user, role)

    def list_users(self, limit: int, offset: int) -> tuple[list[User], int]:
        return self.repository.list(limit, offset)
