import logging

from fastapi import (
    HTTPException,
    Request,
)
from fastapi.exceptions import (
    RequestValidationError,
)
from fastapi.responses import JSONResponse
from starlette.exceptions import (
    HTTPException as StarletteHTTPException,
)

from app.core.logging import (
    request_id_context,
)


logger = logging.getLogger(__name__)


async def http_exception_handler(
    request: Request,
    exc: HTTPException,
):
    """Handle expected HTTP errors."""

    request_id = request_id_context.get()

    logger.warning(
        "HTTP error | "
        "method=%s path=%s status=%s",
        request.method,
        request.url.path,
        exc.status_code,
    )

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": "http_error",
            "message": str(
                exc.detail
            ),
            "request_id": request_id,
        },
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
):
    """Handle request validation errors."""

    request_id = request_id_context.get()

    logger.warning(
        "Request validation failed | "
        "method=%s path=%s",
        request.method,
        request.url.path,
    )

    return JSONResponse(
        status_code=422,
        content={
            "error": "validation_error",
            "message": "Request validation failed.",
            "details": exc.errors(),
            "request_id": request_id,
        },
    )


async def unhandled_exception_handler(
    request: Request,
    exc: Exception,
):
    """Handle unexpected application errors."""

    request_id = request_id_context.get()

    logger.exception(
        "Unhandled application exception | "
        "method=%s path=%s request_id=%s",
        request.method,
        request.url.path,
        request_id,
        exc_info=exc,
    )

    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_server_error",
            "message": (
                "An unexpected error occurred."
            ),
            "request_id": request_id,
        },
    )


async def starlette_http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
):
    """Handle Starlette HTTP exceptions."""

    request_id = request_id_context.get()

    logger.warning(
        "HTTP exception | "
        "method=%s path=%s status=%s",
        request.method,
        request.url.path,
        exc.status_code,
    )

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": "http_error",
            "message": str(
                exc.detail
            ),
            "request_id": request_id,
        },
    )