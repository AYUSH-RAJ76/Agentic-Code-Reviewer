import httpx
import pytest

from app.core.retry import (
    calculate_retry_delay,
    get_retry_after,
    is_retryable_error,
    is_retryable_status,
    retry_async,
)


def make_http_error(
    status_code: int,
    headers: dict[str, str] | None = None,
) -> httpx.HTTPStatusError:

    request = httpx.Request(
        "GET",
        "https://example.com",
    )

    response = httpx.Response(
        status_code,
        request=request,
        headers=headers or {},
    )

    return httpx.HTTPStatusError(
        "HTTP error",
        request=request,
        response=response,
    )


def test_retryable_status_codes():
    assert is_retryable_status(408)
    assert is_retryable_status(425)
    assert is_retryable_status(429)
    assert is_retryable_status(500)
    assert is_retryable_status(502)
    assert is_retryable_status(503)
    assert is_retryable_status(504)


def test_non_retryable_status_codes():
    assert not is_retryable_status(400)
    assert not is_retryable_status(401)
    assert not is_retryable_status(403)
    assert not is_retryable_status(404)


def test_retryable_http_error():
    error = make_http_error(500)

    assert is_retryable_error(error)


def test_non_retryable_http_error():
    error = make_http_error(404)

    assert not is_retryable_error(error)


def test_retry_after_header():
    error = make_http_error(
        429,
        headers={
            "Retry-After": "5",
        },
    )

    assert get_retry_after(error) == 5.0


def test_invalid_retry_after_header():
    error = make_http_error(
        429,
        headers={
            "Retry-After": "invalid",
        },
    )

    assert get_retry_after(error) is None


def test_calculate_retry_delay_without_jitter():
    assert calculate_retry_delay(
        attempt=1,
        base_delay=1.0,
        max_delay=10.0,
        jitter=False,
    ) == 1.0

    assert calculate_retry_delay(
        attempt=2,
        base_delay=1.0,
        max_delay=10.0,
        jitter=False,
    ) == 2.0

    assert calculate_retry_delay(
        attempt=3,
        base_delay=1.0,
        max_delay=10.0,
        jitter=False,
    ) == 4.0


@pytest.mark.asyncio
async def test_transient_error_then_success(
    monkeypatch,
):
    attempts = 0

    async def fake_sleep(delay):
        return None

    monkeypatch.setattr(
        "app.core.retry.asyncio.sleep",
        fake_sleep,
    )

    @retry_async(
        max_attempts=3,
        base_delay=1.0,
        jitter=False,
    )
    async def operation():
        nonlocal attempts

        attempts += 1

        if attempts < 3:
            raise httpx.ConnectError(
                "temporary failure"
            )

        return "success"

    result = await operation()

    assert result == "success"
    assert attempts == 3


@pytest.mark.asyncio
async def test_permanent_error_is_not_retried():
    attempts = 0

    @retry_async(
        max_attempts=3,
        base_delay=1.0,
    )
    async def operation():
        nonlocal attempts

        attempts += 1

        raise make_http_error(404)

    with pytest.raises(
        httpx.HTTPStatusError
    ):
        await operation()

    assert attempts == 1


@pytest.mark.asyncio
async def test_retry_exhausted(
    monkeypatch,
):
    attempts = 0

    async def fake_sleep(delay):
        return None

    monkeypatch.setattr(
        "app.core.retry.asyncio.sleep",
        fake_sleep,
    )

    @retry_async(
        max_attempts=3,
        base_delay=1.0,
        jitter=False,
    )
    async def operation():
        nonlocal attempts

        attempts += 1

        raise httpx.ConnectError(
            "temporary failure"
        )

    with pytest.raises(
        httpx.ConnectError
    ):
        await operation()

    assert attempts == 3


@pytest.mark.asyncio
async def test_retry_after_is_used(
    monkeypatch,
):
    delays = []

    async def fake_sleep(delay):
        delays.append(delay)

    monkeypatch.setattr(
        "app.core.retry.asyncio.sleep",
        fake_sleep,
    )

    attempts = 0

    @retry_async(
        max_attempts=2,
        base_delay=1.0,
        max_delay=10.0,
        jitter=False,
    )
    async def operation():
        nonlocal attempts

        attempts += 1

        raise make_http_error(
            429,
            headers={
                "Retry-After": "5",
            },
        )

    with pytest.raises(
        httpx.HTTPStatusError
    ):
        await operation()

    assert attempts == 2
    assert delays == [5.0]


def test_invalid_max_attempts():
    with pytest.raises(ValueError):
        retry_async(max_attempts=0)


def test_invalid_base_delay():
    with pytest.raises(ValueError):
        retry_async(base_delay=-1)


def test_invalid_max_delay():
    with pytest.raises(ValueError):
        retry_async(max_delay=-1)