from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select

from app.persistence.database import AsyncSessionLocal
from app.persistence.models import Finding, Review

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


def _review_summary(review: Review) -> dict:
    return {
        "id": review.id,
        "owner": review.owner,
        "repo": review.repo,
        "pull_number": review.pull_number,
        "head_sha": review.head_sha,
        "branch": review.branch,
        "status": review.status,
        "overall_risk": review.overall_risk,
        "summary": review.summary,
        "created_at": review.created_at,
        "updated_at": review.updated_at,
    }


def _finding_detail(finding: Finding) -> dict:
    return {
        "id": finding.id,
        "severity": finding.severity,
        "title": finding.title,
        "file": finding.file,
        "line": finding.line,
        "description": finding.description,
        "suggestion": finding.suggestion,
        "confidence": finding.confidence,
    }


@router.get("/overview")
async def dashboard_overview() -> dict:
    async with AsyncSessionLocal() as session:
        total_reviews = await session.scalar(select(func.count(Review.id))) or 0
        completed_reviews = await session.scalar(
            select(func.count(Review.id)).where(Review.status == "completed")
        ) or 0
        failed_reviews = await session.scalar(
            select(func.count(Review.id)).where(Review.status == "failed")
        ) or 0
        total_findings = await session.scalar(select(func.count(Finding.id))) or 0
        critical_findings = await session.scalar(
            select(func.count(Finding.id)).where(Finding.severity == "critical")
        ) or 0
        recent = (
            await session.execute(
                select(Review).order_by(Review.created_at.desc()).limit(10)
            )
        ).scalars().all()

    return {
        "total_reviews": total_reviews,
        "completed_reviews": completed_reviews,
        "failed_reviews": failed_reviews,
        "open_findings": total_findings,
        "critical_findings": critical_findings,
        "recent_activity": [_review_summary(review) for review in recent],
    }


@router.get("/repositories")
async def dashboard_repositories() -> dict:
    async with AsyncSessionLocal() as session:
        rows = (
            await session.execute(
                select(Review.owner, Review.repo, func.count(Review.id).label("review_count"))
                .group_by(Review.owner, Review.repo)
                .order_by(Review.owner, Review.repo)
            )
        ).all()
    return {
        "repositories": [
            {"owner": owner, "repo": repo, "review_count": count}
            for owner, repo, count in rows
        ]
    }


@router.get("/repositories/{owner}/{repo}/reviews")
async def repository_reviews(owner: str, repo: str) -> dict:
    async with AsyncSessionLocal() as session:
        reviews = (
            await session.execute(
                select(Review)
                .where(Review.owner == owner, Review.repo == repo)
                .order_by(Review.created_at.desc())
            )
        ).scalars().all()
    return {"reviews": [_review_summary(review) for review in reviews]}


@router.get("/reviews/{review_id}")
async def review_detail(review_id: int) -> dict:
    async with AsyncSessionLocal() as session:
        review = await session.get(Review, review_id)
        if review is None:
            raise HTTPException(status_code=404, detail="Review not found")
        findings = (
            await session.execute(
                select(Finding).where(Finding.review_id == review_id).order_by(Finding.id)
            )
        ).scalars().all()
    return {"review": _review_summary(review), "findings": [_finding_detail(finding) for finding in findings]}
