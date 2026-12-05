import logging
import uuid

from fastapi import Request

from app.core.logging import (
    correlation_id_context,
    request_id_context,
)
from app.core.metrics import record_request


logger = logging.getLogger(__name__)


async def request_context_middleware(
    request: Request,
    call_next,
):
    """Attach a unique request ID to every request."""

    request_id = request.headers.get(
        "X-Request-ID"
    )

    if not request_id:
        request_id = str(
            uuid.uuid4()
        )

    token = request_id_context.set(
        request_id
    )
    correlation_token = correlation_id_context.set(
        request.headers.get("X-Correlation-ID", request_id)
    )
    started = __import__("time").perf_counter()

    try:

        response = await call_next(
            request
        )

        response.headers[
            "X-Request-ID"
        ] = request_id
        response.headers["X-Correlation-ID"] = correlation_id_context.get()
        record_request(request.url.path, request.method, response.status_code, __import__("time").perf_counter() - started)

        return response

    finally:

        request_id_context.reset(
            token
        )
        correlation_id_context.reset(correlation_token)
