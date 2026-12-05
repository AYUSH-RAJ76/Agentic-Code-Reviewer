import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.persistence.database import (
    check_database,
)
from app.services.job_service import job_manager


logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["health"],
)


@router.get("/health")
async def health_check():
    """
    Liveness check.
    """

    return {
        "status": "healthy",
        "service": "ai-code-review-agent",
        "jobs": {"workers": len(job_manager.workers), "queued": job_manager.queue.qsize()},
    }


@router.get("/ready")
async def readiness_check():
    """
    Readiness check for application dependencies.
    """

    database_ok = await check_database()

    if not database_ok:

        logger.error(
            "Database readiness check failed"
        )

        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "service": "ai-code-review-agent",
                "checks": {
                    "database": "failed",
                    "jobs": "unknown",
                },
            },
        )

    return {
        "status": "ready",
        "service": "ai-code-review-agent",
        "checks": {
            "database": "ok",
            "jobs": "ok" if job_manager.workers else "starting",
        },
    }
