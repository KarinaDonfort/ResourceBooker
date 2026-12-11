from fastapi import Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories.booking_repository import BookingRepository
from app.repositories.resource_repository import ResourceRepository
from app.repositories.user_repository import UserRepository
from app.services.booking_service import BookingService
from app.services.resource_service import ResourceService
from app.services.user_service import UserService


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
