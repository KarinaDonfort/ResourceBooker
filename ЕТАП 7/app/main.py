from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from http import HTTPStatus

import httpx
from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api import auth, bookings, exchange_rates, files, resources, tasks, users
from app.config import settings
from app.errors import ApiError
from app.services.exchange_rate_service import ExchangeRateService
from app.services.notification_tasks import NotificationTaskManager


class RequestBodyTooLarge(Exception):
    pass


class RequestBodyLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length")
        if content_length is not None:
            try:
                declared_length = int(content_length)
            except ValueError:
                declared_length = 0
            if declared_length > settings.max_request_body_bytes:
                await self._too_large(scope, receive, send)
                return

        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > settings.max_request_body_bytes:
                    raise RequestBodyTooLarge
            return message

        try:
            await self.app(scope, limited_receive, send)
        except RequestBodyTooLarge:
            await self._too_large(scope, receive, send)

    @staticmethod
    async def _too_large(scope: Scope, receive: Receive, send: Send) -> None:
        response = JSONResponse(
            status_code=413,
            content={
                "type": "about:blank",
                "title": "Content Too Large",
                "status": 413,
                "detail": "Request body exceeds the configured size limit",
                "instance": scope["path"],
            },
            media_type="application/problem+json",
        )
        await response(scope, receive, send)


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
    oauth_http_client = httpx.AsyncClient(timeout=settings.external_api_timeout_seconds)
    application.state.exchange_rate_service = exchange_service
    application.state.notification_task_manager = notification_tasks
    application.state.oauth_http_client = oauth_http_client
    await notification_tasks.start()
    try:
        yield
    finally:
        await notification_tasks.stop()
        await exchange_service.close()
        await oauth_http_client.aclose()


app = FastAPI(
    title=settings.app_name,
    description="Resource booking platform API",
    version="0.7.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.add_middleware(RequestBodyLimitMiddleware)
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
