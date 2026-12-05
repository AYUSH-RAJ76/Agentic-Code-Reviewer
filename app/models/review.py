from typing import Literal

from pydantic import BaseModel, Field


Severity = Literal[
    "critical",
    "high",
    "medium",
    "low",
    "info",
]


class ReviewFinding(BaseModel):
    severity: Severity

    title: str = Field(
        min_length=1,
        max_length=200,
    )

    file: str

    line: int | None

    description: str

    suggestion: str

    confidence: float = Field(
        ge=0.0,
        le=1.0,
    )


class ReviewResult(BaseModel):
    summary: str

    findings: list[ReviewFinding]

    overall_risk: Severity