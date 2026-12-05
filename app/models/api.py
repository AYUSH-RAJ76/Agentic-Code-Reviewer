from pydantic import BaseModel, Field
from typing import Any

from app.models.review import ReviewFinding


class GitHubReviewRequest(BaseModel):
    owner: str = Field(min_length=1)
    repo: str = Field(min_length=1)
    pull_number: int = Field(gt=0)


class GitHubReviewResponse(BaseModel):
    owner: str
    repo: str
    pull_number: int
    summary: str
    overall_risk: str
    findings: list[ReviewFinding]
    finding_count: int

    validation: dict[str, Any] | None = None