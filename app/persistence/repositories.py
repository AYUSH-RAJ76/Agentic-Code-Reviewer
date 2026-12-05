from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.review import ReviewFinding
from app.persistence.models import Finding, Review
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select


class ReviewRepository:

    def __init__(
        self,
        session: AsyncSession,
    ) -> None:
        self.session = session
    async def delete_old_reviews(
        self,
        retention_days: int,
    ) -> int:
        """Delete reviews older than the retention period."""

        if retention_days <= 0:
            return 0

        cutoff = datetime.now(timezone.utc) - timedelta(
            days=retention_days
        )

        result = await self.session.execute(
            select(Review).where(
                Review.created_at < cutoff
            )
        )

        old_reviews = result.scalars().all()

        for review in old_reviews:
            await self.session.delete(review)

        await self.session.commit()

        return len(old_reviews)

    async def create_review(
        self,
        *,
        owner: str,
        repo: str,
        pull_number: int,
        head_sha: str,
        branch: str | None = None,
        status: str = "completed",
        overall_risk: str | None = None,
        summary: str | None = None,
    ) -> Review:

        review = Review(
            owner=owner,
            repo=repo,
            pull_number=pull_number,
            head_sha=head_sha,
            branch=branch,
            status=status,
            overall_risk=overall_risk,
            summary=summary,
        )

        self.session.add(review)

        await self.session.flush()

        return review

    async def get_review(
        self,
        review_id: int,
    ) -> Review | None:

        result = await self.session.execute(
            select(Review).where(
                Review.id == review_id
            )
        )

        return result.scalar_one_or_none()

    async def get_review_by_commit(
        self,
        *,
        owner: str,
        repo: str,
        pull_number: int,
        head_sha: str,
    ) -> Review | None:

        result = await self.session.execute(
            select(Review).where(
                Review.owner == owner,
                Review.repo == repo,
                Review.pull_number == pull_number,
                Review.head_sha == head_sha,
            )
        )

        return result.scalar_one_or_none()

    async def list_reviews(
        self,
        *,
        owner: str,
        repo: str,
        pull_number: int | None = None,
    ) -> Sequence[Review]:

        query = select(Review).where(
            Review.owner == owner,
            Review.repo == repo,
        )

        if pull_number is not None:
            query = query.where(
                Review.pull_number == pull_number
            )

        query = query.order_by(
            Review.created_at.desc()
        )

        result = await self.session.execute(query)

        return result.scalars().all()

    async def add_finding(
        self,
        *,
        review_id: int,
        finding: ReviewFinding,
    ) -> Finding:

        db_finding = Finding(
            review_id=review_id,
            severity=finding.severity,
            title=finding.title,
            file=finding.file,
            line=finding.line,
            description=finding.description,
            suggestion=finding.suggestion,
            confidence=finding.confidence,
        )

        self.session.add(db_finding)

        await self.session.flush()

        return db_finding

    async def add_findings(
        self,
        *,
        review_id: int,
        findings: list[ReviewFinding],
    ) -> list[Finding]:

        db_findings: list[Finding] = []

        for finding in findings:
            db_finding = await self.add_finding(
                review_id=review_id,
                finding=finding,
            )

            db_findings.append(db_finding)

        return db_findings

    async def get_findings(
        self,
        review_id: int,
    ) -> Sequence[Finding]:

        result = await self.session.execute(
            select(Finding)
            .where(Finding.review_id == review_id)
            .order_by(Finding.id)
        )

        return result.scalars().all()

    async def update_review_result(
        self,
        *,
        review_id: int,
        status: str,
        overall_risk: str | None,
        summary: str | None,
    ) -> Review | None:

        review = await self.get_review(review_id)

        if review is None:
            return None

        review.status = status
        review.overall_risk = overall_risk
        review.summary = summary

        await self.session.flush()

        return review

    async def save_review(
        self,
        *,
        owner: str,
        repo: str,
        pull_number: int,
        head_sha: str,
        branch: str | None,
        status: str,
        overall_risk: str | None,
        summary: str | None,
        findings: list[ReviewFinding],
    ) -> Review:

        existing_review = await self.get_review_by_commit(
            owner=owner,
            repo=repo,
            pull_number=pull_number,
            head_sha=head_sha,
        )

        if existing_review is not None:

            if existing_review.status == "completed":
                return existing_review

            existing_review.branch = branch
            existing_review.status = status
            existing_review.overall_risk = overall_risk
            existing_review.summary = summary

            existing_findings = await self.get_findings(
                existing_review.id
            )

            for existing_finding in existing_findings:
                await self.session.delete(existing_finding)

            await self.session.flush()

            await self.add_findings(
                review_id=existing_review.id,
                findings=findings,
            )

            await self.session.flush()

            return existing_review

        review = await self.create_review(
            owner=owner,
            repo=repo,
            pull_number=pull_number,
            head_sha=head_sha,
            branch=branch,
            status=status,
            overall_risk=overall_risk,
            summary=summary,
        )

        await self.add_findings(
            review_id=review.id,
            findings=findings,
        )

        return review

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()