import asyncio
import functools
import logging
import random
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

import httpx


logger = logging.getLogger(__name__)

T = TypeVar("T")


RETRYABLE_STATUS_CODES = {
    408,  # Request Timeout
    425,  # Too Early
    429,  # Too Many Requests
}


def is_retryable_status(status_code: int) -> bool:
    """
    Return True when an HTTP status represents a
    potentially transient failure.
    """

    return (
        status_code in RETRYABLE_STATUS_CODES
        or 500 <= status_code <= 599
    )


def is_retryable_error(exc: Exception) -> bool:
    """
    Determine whether an exception should be retried.
    """

    # Network / connection failures
    if isinstance(
        exc,
        (
            httpx.TimeoutException,
            httpx.NetworkError,
            httpx.RemoteProtocolError,
        ),
    ):
        return True

    # HTTP response errors
    if isinstance(exc, httpx.HTTPStatusError):
        return is_retryable_status(
            exc.response.status_code
        )

    # Everything else is considered permanent.
    return False


def get_retry_after(
    exc: Exception,
) -> float | None:
    """
    Extract Retry-After from an HTTP response when available.

    Returns seconds to wait, or None if unavailable/invalid.
    """

    if not isinstance(exc, httpx.HTTPStatusError):
        return None

    response = exc.response

    retry_after = response.headers.get(
        "Retry-After"
    )

    if retry_after is None:
        return None

    try:
        seconds = float(retry_after)
    except ValueError:
        return None

    if seconds < 0:
        return None

    return seconds


def calculate_retry_delay(
    attempt: int,
    base_delay: float,
    max_delay: float,
    jitter: bool,
) -> float:
    """
    Calculate exponential backoff delay.
    """

    delay = min(
        base_delay * (2 ** (attempt - 1)),
        max_delay,
    )

    if jitter:
        delay = random.uniform(
            delay * 0.5,
            delay,
        )

    return delay


def retry_async(
    *,
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 10.0,
    jitter: bool = True,
) -> Callable:
    """
    Decorator for retrying async operations.

    Only retryable errors are retried.

    max_attempts includes the initial attempt.
    """

    if max_attempts < 1:
        raise ValueError(
            "max_attempts must be at least 1"
        )

    if base_delay < 0:
        raise ValueError(
            "base_delay cannot be negative"
        )

    if max_delay < 0:
        raise ValueError(
            "max_delay cannot be negative"
        )

    def decorator(
        func: Callable[..., Awaitable[T]],
    ) -> Callable[..., Awaitable[T]]:

        @functools.wraps(func)
        async def wrapper(
            *args: Any,
            **kwargs: Any,
        ) -> T:

            for attempt in range(
                1,
                max_attempts + 1,
            ):
                try:
                    return await func(
                        *args,
                        **kwargs,
                    )

                except Exception as exc:

                    # Permanent error OR final attempt.
                    if (
                        attempt >= max_attempts
                        or not is_retryable_error(exc)
                    ):
                        raise

                    retry_after = get_retry_after(
                        exc
                    )

                    if retry_after is not None:
                        delay = min(
                            retry_after,
                            max_delay,
                        )
                    else:
                        delay = calculate_retry_delay(
                            attempt=attempt,
                            base_delay=base_delay,
                            max_delay=max_delay,
                            jitter=jitter,
                        )

                    logger.warning(
                        "Retrying %s "
                        "(attempt %s/%s) "
                        "in %.2f seconds. "
                        "Reason: %s",
                        func.__name__,
                        attempt,
                        max_attempts,
                        delay,
                        type(exc).__name__,
                    )

                    await asyncio.sleep(delay)

            raise RuntimeError(
                "Retry loop exited unexpectedly."
            )

        return wrapper

    return decorator