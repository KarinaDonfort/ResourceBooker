from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from http import HTTPStatus

from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request
from starlette.responses import Response

from app.api import auth, bookings, exchange_rates, files, resources, tasks, users
from app.config import settings
from app.errors import ApiError
from app.services.exchange_rate_service import ExchangeRateService
from app.services.notification_tasks import NotificationTaskManager


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    exchange_service = ExchangeRateService(
        api_url=settings.exchange_rate_api_url,
        timeout_seconds=settings.external_api_timeout_seconds,
        cache_ttl_seconds=settings.exchange_rate_cache_ttl_seconds,
    )
    notification_tasks = NotificationTaskManager(
        processing_delay_seconds=settings.notification_processing_delay_seconds
    )
    application.state.exchange_rate_service = exchange_service
    application.state.notification_task_manager = notification_tasks
    await notification_tasks.start()
    try:
        yield
    finally:
        await notification_tasks.stop()
        await exchange_service.close()


app = FastAPI(
    title=settings.app_name,
    description="Resource booking platform API",
    version="0.6.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(users.router)
app.include_router(auth.router)
app.include_router(resources.router)
app.include_router(bookings.router)
app.include_router(files.router)
app.include_router(exchange_rates.router)
app.include_router(tasks.router)


@app.middleware("http")
async def add_security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if settings.enable_hsts:
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains"
        )
    return response


def problem_response(
    request: Request,
    status_code: int,
    title: str,
    detail: str,
    *,
    errors: list[dict[str, object]] | None = None,
) -> JSONResponse:
    content: dict[str, object] = {
        "type": "about:blank",
        "title": title,
        "status": status_code,
        "detail": detail,
        "instance": request.url.path,
    }
    if errors is not None:
        content["errors"] = errors
    return JSONResponse(
        status_code=status_code,
        content=content,
        media_type="application/problem+json",
    )


@app.exception_handler(ApiError)
async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
    return problem_response(request, exc.status_code, exc.title, exc.detail)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    return problem_response(
        request,
        422,
        "Unprocessable Entity",
        "Request validation failed",
        errors=jsonable_encoder(exc.errors()),
    )


@app.exception_handler(StarletteHTTPException)
async def handle_http_error(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    title = HTTPStatus(exc.status_code).phrase
    return problem_response(request, exc.status_code, title, str(exc.detail))


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {"app": settings.app_name}
