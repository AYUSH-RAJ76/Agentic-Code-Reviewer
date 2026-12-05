from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.persistence.models import Review


class ReviewHistoryService:
    """
    Service for retrieving previous reviews from persistent storage.

    This layer is intentionally separate from LangGraph.
    LangGraph integration will be added in a later phase.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_recent_reviews(
        self,
        owner: str,
        repo: str,
        limit: int = 5,
    ) -> list[Review]:
        """
        Return the most recent reviews for a repository.
        """

        if limit <= 0:
            return []

        query = (
            select(Review)
            .options(selectinload(Review.findings))
            .where(
                Review.owner == owner,
                Review.repo == repo,
            )
            .order_by(Review.created_at.desc())
            .limit(limit)
        )

        result = await self.session.execute(query)

        return list(result.scalars().all())

    async def get_branch_history(
        self,
        owner: str,
        repo: str,
        branch: str,
        limit: int = 5,
    ) -> list[Review]:
        """
        Return recent reviews for a specific repository branch.
        """

        if limit <= 0:
            return []

        query = (
            select(Review)
            .options(selectinload(Review.findings))
            .where(
                Review.owner == owner,
                Review.repo == repo,
                Review.branch == branch,
            )
            .order_by(Review.created_at.desc())
            .limit(limit)
        )

        result = await self.session.execute(query)

        return list(result.scalars().all())

    async def get_previous_review(
        self,
        owner: str,
        repo: str,
        pull_number: int,
        head_sha: str,
    ) -> Review | None:
        """
        Find the review for a specific PR commit.
        """

        query = (
            select(Review)
            .options(selectinload(Review.findings))
            .where(
                Review.owner == owner,
                Review.repo == repo,
                Review.pull_number == pull_number,
                Review.head_sha == head_sha,
            )
        )

        result = await self.session.execute(query)

        return result.scalar_one_or_none()

    async def get_pr_history(
        self,
        owner: str,
        repo: str,
        pull_number: int,
        limit: int = 10,
    ) -> list[Review]:
        """
        Return review history for a specific pull request.
        """

        if limit <= 0:
            return []

        query = (
            select(Review)
            .options(selectinload(Review.findings))
            .where(
                Review.owner == owner,
                Review.repo == repo,
                Review.pull_number == pull_number,
            )
            .order_by(Review.created_at.desc())
            .limit(limit)
        )

        result = await self.session.execute(query)

        return list(result.scalars().all())


def build_historical_context(
    reviews: list[Review],
    max_findings_per_review: int = 5,
) -> str:
    """
    Convert stored review history into compact text
    that can later be supplied to an AI reviewer.
    """

    if not reviews:
        return "No previous review history is available."

    sections: list[str] = []

    for review in reviews:
        lines = [
            f"Repository: {review.owner}/{review.repo}",
            f"PR: #{review.pull_number}",
            f"Commit: {review.head_sha}",
            f"Branch: {review.branch}",
            f"Status: {review.status}",
            f"Overall risk: {review.overall_risk}",
        ]

        if review.summary:
            lines.append(
                f"Summary: {review.summary}"
            )

        findings = review.findings[
            :max_findings_per_review
        ]

        if findings:
            lines.append("Previous findings:")

            for finding in findings:
                location = finding.file

                if finding.line is not None:
                    location += f":{finding.line}"

                lines.append(
                    f"- [{finding.severity}] "
                    f"{finding.title} "
                    f"({location})"
                )

        sections.append(
            "\n".join(lines)
        )

    return "\n\n--- Previous Review ---\n\n".join(
        sections
    )