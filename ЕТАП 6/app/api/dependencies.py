from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import User
from app.repositories.booking_repository import BookingRepository
from app.repositories.resource_repository import ResourceRepository
from app.repositories.user_repository import UserRepository
from app.services.booking_service import BookingService
from app.services.exchange_rate_service import ExchangeRateService
from app.services.notification_tasks import NotificationTaskManager
from app.services.resource_service import ResourceService
from app.services.user_service import UserService
from app.api.auth_dependencies import require_roles


def get_user_service(db: Session = Depends(get_db)) -> UserService:
    return UserService(UserRepository(db))


def get_resource_service(db: Session = Depends(get_db)) -> ResourceService:
    return ResourceService(ResourceRepository(db), UserRepository(db))


def get_booking_service(db: Session = Depends(get_db)) -> BookingService:
    return BookingService(
        BookingRepository(db),
        ResourceRepository(db),
        UserRepository(db),
    )


def get_admin_user(user: User = Depends(require_roles("admin"))) -> User:
    return user


def get_manager_or_admin(
    user: User = Depends(require_roles("manager", "admin")),
) -> User:
    return user


def get_exchange_rate_service(request: Request) -> ExchangeRateService:
    return request.app.state.exchange_rate_service


def get_notification_task_manager(request: Request) -> NotificationTaskManager:
    return request.app.state.notification_task_manager
