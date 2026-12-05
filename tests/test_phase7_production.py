import sys

import httpx
import pytest
from sqlalchemy import delete

from app.core.rate_limit import RateLimiter
from app.core.retry import retry_async
from app.validation.test_runner import TestRunner
from app.persistence.database import AsyncSessionLocal, init_db
from app.persistence.jobs import Job
from app.services.job_service import job_manager


def test_rate_limiter_returns_retry_after():
    limiter = RateLimiter(limit=1, window_seconds=30)
    assert limiter.check("client")[0]
    allowed, retry_after = limiter.check("client")
    assert not allowed
    assert retry_after > 0


@pytest.mark.asyncio
async def test_retry_does_not_retry_permanent_error():
    attempts = 0

    @retry_async(max_attempts=3)
    async def operation():
        nonlocal attempts
        attempts += 1
        request = httpx.Request("GET", "https://example.test")
        response = httpx.Response(401, request=request)
        raise httpx.HTTPStatusError("unauthorized", request=request, response=response)

    with pytest.raises(httpx.HTTPStatusError):
        await operation()
    assert attempts == 1


@pytest.mark.asyncio
async def test_subprocess_timeout_is_reported():
    result = await TestRunner().run(
        [sys.executable, "-c", "import time; time.sleep(10)"],
        cwd=".",
        timeout=1,
    )
    assert result.timed_out
    assert not result.passed


@pytest.mark.asyncio
async def test_review_job_is_persisted_and_deduplicated():
    await init_db()
    async with AsyncSessionLocal() as session:
        await session.execute(delete(Job))
        await session.commit()

    while not job_manager.queue.empty():
        job_manager.queue.get_nowait()
        job_manager.queue.task_done()

    payload = {"owner": "owner", "repo": "repo", "pull_number": 7}
    first = await job_manager.submit_review(payload)
    second = await job_manager.submit_review(payload)

    assert first.id == second.id
    assert first.status == "pending"
