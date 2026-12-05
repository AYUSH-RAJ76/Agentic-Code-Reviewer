from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.models.review import ReviewResult
from app.services.review_service import ReviewService


router = APIRouter(
    prefix="/reviews",
    tags=["reviews"],
)


class ReviewPRRequest(BaseModel):
    owner: str = Field(min_length=1)
    repo: str = Field(min_length=1)
    pull_number: int = Field(gt=0)


@router.post("/github", response_model=ReviewResult)
async def review_github_pull_request(
    request: ReviewPRRequest,
) -> ReviewResult:

    try:
        service = ReviewService()

        return await service.review_pull_request(
            owner=request.owner,
            repo=request.repo,
            pull_number=request.pull_number,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to review pull request: {exc}",
        ) from exc