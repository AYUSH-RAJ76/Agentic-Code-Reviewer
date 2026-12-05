from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.persistence.database import AsyncSessionLocal
from app.persistence.jobs import get_job, job_public
from app.services.job_service import job_manager

router = APIRouter(prefix="/jobs", tags=["jobs"])


class ReviewJobRequest(BaseModel):
    owner: str = Field(min_length=1, max_length=255, pattern=r"^[A-Za-z0-9_.-]+$")
    repo: str = Field(min_length=1, max_length=255, pattern=r"^[A-Za-z0-9_.-]+$")
    pull_number: int = Field(gt=0)
    head_sha: str | None = Field(default=None, min_length=7, max_length=255)


@router.post("/reviews/github", status_code=202)
async def create_review_job(request: ReviewJobRequest):
    job = await job_manager.submit_review(request.model_dump())
    return job_public(job)


@router.get("/{job_id}")
async def read_job(job_id: int):
    async with AsyncSessionLocal() as session:
        job = await get_job(session, job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return job_public(job)
