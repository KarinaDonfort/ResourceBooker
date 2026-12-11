from http import HTTPStatus

from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request

from app.api import bookings, files, resources, users
from app.config import settings
from app.errors import ApiError

app = FastAPI(
    title=settings.app_name,
    description="Resource booking platform API",
    version="0.1.0",
)
app.include_router(users.router)
app.include_router(resources.router)
app.include_router(bookings.router)
app.include_router(files.router)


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
