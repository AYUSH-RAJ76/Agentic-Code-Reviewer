from contextlib import asynccontextmanager
import logging
from collections.abc import AsyncIterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.routes.health import router as health_router
from app.api.routes.webhooks import router as webhook_router
from app.api.routes.jobs import router as jobs_router
from app.api.routes.dashboard import router as dashboard_router
from app.core.config import get_settings
from app.core.exceptions import (
    http_exception_handler,
    starlette_http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.logging import configure_logging
from app.core.metrics import prometheus_text
from app.core.rate_limit import RateLimiter, client_key
from app.middleware.request_context import request_context_middleware
from app.middleware.security import SecurityHeadersMiddleware
from app.models.api import GitHubReviewRequest, GitHubReviewResponse
from app.persistence.database import dispose_database, init_db
from app.services.job_service import job_manager

settings = get_settings()
configure_logging(settings.log_format)
logger = logging.getLogger(__name__)
rate_limiter = RateLimiter(settings.rate_limit_requests, settings.rate_limit_window_seconds)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Initialize missing tables and close the DB pool on shutdown.

    `create_all` creates missing tables but does not migrate existing schemas.
    Use Alembic migrations for schema changes in production.
    """
    await init_db()
    await job_manager.start()
    logger.info("Database initialization completed")
    try:
        yield
    finally:
        await dispose_database()
        await job_manager.stop()
        logger.info("Database connection pool disposed")


app = FastAPI(
    title="AI Code Review Agent",
    description="Autonomous AI-powered GitHub PR review system",
    version="0.2.0",
    lifespan=lifespan,
)

# Request ID middleware
app.middleware("http")(request_context_middleware)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if request.url.path not in {"/health", "/ready", "/metrics"}:
        allowed, retry_after = rate_limiter.check(client_key(request))
        if not allowed:
            return PlainTextResponse(
                "Rate limit exceeded. Try again later.", status_code=429,
                headers={"Retry-After": str(retry_after)},
            )
    return await call_next(request)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.allowed_hosts,
)
app.add_middleware(
    SecurityHeadersMiddleware,
    production=settings.app_env == "production",
)

app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(
    StarletteHTTPException,
    starlette_http_exception_handler,
)
app.add_exception_handler(
    RequestValidationError,
    validation_exception_handler,
)
app.add_exception_handler(Exception, unhandled_exception_handler)

app.include_router(health_router)
app.include_router(webhook_router)
app.include_router(jobs_router)
app.include_router(dashboard_router)


@app.get("/metrics", include_in_schema=False)
async def metrics() -> PlainTextResponse:
    return PlainTextResponse(prometheus_text(), media_type="text/plain; version=0.0.4")


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "service": "ai-code-review-agent",
        "version": "0.2.0",
        "status": "running",
    }


@app.post(
    "/reviews/github",
    response_model=GitHubReviewResponse,
)
async def review_github_pull_request(
    request: GitHubReviewRequest,
) -> GitHubReviewResponse:
    logger.info(
        "Starting GitHub PR review: owner=%s repo=%s pr=%s",
        request.owner,
        request.repo,
        request.pull_number,
    )

    initial_state = {
        "owner": request.owner,
        "repo": request.repo,
        "pull_number": request.pull_number,
    }

    try:
        from app.graph.graph import review_graph
        result = await review_graph.ainvoke(initial_state)
        findings = result.get("verified_findings", [])
        overall_risk = result.get("overall_risk", "info")
        summary = result.get("summary", "No summary generated.")

        logger.info(
            "GitHub PR review completed: owner=%s repo=%s pr=%s findings=%s risk=%s",
            request.owner,
            request.repo,
            request.pull_number,
            len(findings),
            overall_risk,
        )

        return GitHubReviewResponse(
            owner=request.owner,
            repo=request.repo,
            pull_number=request.pull_number,
            summary=summary,
            overall_risk=overall_risk,
            findings=findings,
            finding_count=len(findings),
            validation=result.get("validation"),
        )
    except Exception:
        logger.exception(
            "GitHub PR review failed: owner=%s repo=%s pr=%s",
            request.owner,
            request.repo,
            request.pull_number,
        )
        raise
