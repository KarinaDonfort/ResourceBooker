from fastapi import APIRouter, Depends, Query, Response, status

from app.api.auth_dependencies import get_auth_service, get_current_user
from app.api.dependencies import get_oauth_service
from app.models.entities import User
from app.schemas.auth import (
    LoginRequest,
    OAuthAuthorizationResponse,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
)
from app.schemas.users import UserResponse
from app.services.auth_service import AuthService
from app.services.oauth_service import OAuthService

router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Зареєструвати користувача",
    description="Створює клієнта та зберігає пароль лише у хешованому вигляді.",
)
def register(
    payload: RegisterRequest,
    service: AuthService = Depends(get_auth_service),
) -> UserResponse:
    return service.register(payload)


@router.post(
    "/login",
    response_model=TokenPair,
    summary="Увійти",
    description="Перевіряє пароль і повертає access та refresh JWT.",
)
def login(
    payload: LoginRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenPair:
    return service.login(payload)


@router.post(
    "/refresh",
    response_model=TokenPair,
    summary="Оновити токени",
    description="Одноразово використовує refresh token і видає нову пару токенів.",
)
def refresh(
    payload: RefreshRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenPair:
    return service.refresh(payload.refresh_token)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Вийти з системи",
    description="Відкликає переданий refresh token.",
)
def logout(
    payload: RefreshRequest,
    service: AuthService = Depends(get_auth_service),
) -> Response:
    service.logout(payload.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Переглянути поточного користувача",
    description="Потребує чинний access token у заголовку Authorization.",
)
def get_me(user: User = Depends(get_current_user)) -> UserResponse:
    return user


@router.get(
    "/oauth/google/start",
    response_model=OAuthAuthorizationResponse,
    summary="Почати вхід через Google",
)
def start_google_oauth(
    service: OAuthService = Depends(get_oauth_service),
) -> OAuthAuthorizationResponse:
    return OAuthAuthorizationResponse(authorization_url=service.start_google())


@router.get(
    "/oauth/google/callback",
    response_model=TokenPair,
    summary="Завершити вхід через Google",
)
async def finish_google_oauth(
    code: str = Query(min_length=1, max_length=2048),
    state: str = Query(min_length=32, max_length=128),
    service: OAuthService = Depends(get_oauth_service),
) -> TokenPair:
    return await service.finish_google(code=code, state=state)
