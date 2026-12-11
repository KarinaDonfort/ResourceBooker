from fastapi import APIRouter, Depends, Query, status

from app.api.auth_dependencies import get_current_user
from app.api.dependencies import get_admin_user, get_user_service
from app.errors import ApiError
from app.models.entities import User
from app.schemas.common import Page
from app.schemas.users import UserCreate, UserResponse, UserRoleUpdate
from app.services.user_service import UserService

router = APIRouter(prefix="/api/v1/users", tags=["users"])


@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Створити користувача",
    description="Створює користувача, якого можна призначити власником або клієнтом.",
)
def create_user(
    payload: UserCreate,
    service: UserService = Depends(get_user_service),
    _: User = Depends(get_admin_user),
) -> UserResponse:
    return service.create_user(payload)


@router.get(
    "",
    response_model=Page[UserResponse],
    summary="Переглянути користувачів",
    description="Повертає сторінку користувачів.",
)
def list_users(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: UserService = Depends(get_user_service),
    _: User = Depends(get_admin_user),
) -> Page[UserResponse]:
    items, total = service.list_users(limit, offset)
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    summary="Отримати користувача",
    description="Повертає користувача за ідентифікатором.",
)
def get_user(
    user_id: int,
    service: UserService = Depends(get_user_service),
    user: User = Depends(get_current_user),
) -> UserResponse:
    if user.role != "admin" and user.id != user_id:
        raise ApiError(403, "Forbidden", "You can only view your own user record")
    return service.get_user(user_id)


@router.patch(
    "/{user_id}/role",
    response_model=UserResponse,
    summary="Змінити роль користувача",
    description="Доступно лише адміністратору платформи.",
)
def update_user_role(
    user_id: int,
    payload: UserRoleUpdate,
    service: UserService = Depends(get_user_service),
    _: User = Depends(get_admin_user),
) -> UserResponse:
    return service.update_role(user_id, payload.role)
