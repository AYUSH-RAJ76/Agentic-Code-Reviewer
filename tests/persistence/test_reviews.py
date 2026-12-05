import pytest

from app.models.review import ReviewFinding
from app.persistence.database import (
    AsyncSessionLocal,
    engine,
    init_db,
)
from app.persistence.repositories import ReviewRepository


@pytest.mark.asyncio
async def test_create_review_and_findings():

    await init_db()

    async with AsyncSessionLocal() as session:

        repository = ReviewRepository(session)

        finding = ReviewFinding(
            severity="high",
            title="Potential null value",
            file="app/example.py",
            line=42,
            description="Value may be None here.",
            suggestion="Validate the value before using it.",
            confidence=0.95,
        )

        review = await repository.save_review(
            owner="test-owner",
            repo="test-repo",
            pull_number=1,
            head_sha="abc123",
            branch="main",
            status="completed",
            overall_risk="high",
            summary="Found one potential issue.",
            findings=[finding],
        )

        await repository.commit()

        assert review.id is not None

        stored_review = await repository.get_review(
            review.id
        )

        assert stored_review is not None
        assert stored_review.owner == "test-owner"
        assert stored_review.repo == "test-repo"
        assert stored_review.pull_number == 1
        assert stored_review.head_sha == "abc123"
        assert stored_review.overall_risk == "high"

        stored_findings = await repository.get_findings(
            review.id
        )

        assert len(stored_findings) == 1

        stored_finding = stored_findings[0]

        assert stored_finding.severity == "high"
        assert stored_finding.title == "Potential null value"
        assert stored_finding.file == "app/example.py"
        assert stored_finding.line == 42
        assert stored_finding.confidence == 0.95

    await engine.dispose()
@pytest.mark.asyncio
async def test_same_commit_is_not_saved_twice():

    await init_db()

    async with AsyncSessionLocal() as session:

        repository = ReviewRepository(session)

        first = await repository.save_review(
            owner="owner",
            repo="repo",
            pull_number=10,
            head_sha="same-sha",
            branch="main",
            status="completed",
            overall_risk="medium",
            summary="First review",
            findings=[],
        )

        await repository.commit()

        second = await repository.save_review(
            owner="owner",
            repo="repo",
            pull_number=10,
            head_sha="same-sha",
            branch="main",
            status="completed",
            overall_risk="medium",
            summary="Second review",
            findings=[],
        )

        await repository.commit()

        assert first.id == second.id

    await engine.dispose()
@pytest.mark.asyncio
async def test_failed_review_can_be_updated_on_retry():

    await init_db()

    async with AsyncSessionLocal() as session:

        repository = ReviewRepository(session)

        first_finding = ReviewFinding(
            severity="high",
            title="Initial issue",
            file="app/old.py",
            line=10,
            description="Initial failure.",
            suggestion="Fix the issue.",
            confidence=0.80,
        )

        first = await repository.save_review(
            owner="retry-owner",
            repo="retry-repo",
            pull_number=20,
            head_sha="retry-sha",
            branch="feature/test",
            status="failed",
            overall_risk="high",
            summary="Review failed.",
            findings=[first_finding],
        )

        await repository.commit()

        retry_finding = ReviewFinding(
            severity="medium",
            title="Recovered issue",
            file="app/new.py",
            line=25,
            description="Recovered review finding.",
            suggestion="Apply the suggested fix.",
            confidence=0.92,
        )

        second = await repository.save_review(
            owner="retry-owner",
            repo="retry-repo",
            pull_number=20,
            head_sha="retry-sha",
            branch="feature/test",
            status="completed",
            overall_risk="medium",
            summary="Review completed successfully.",
            findings=[retry_finding],
        )

        await repository.commit()

        assert second.id == first.id
        assert second.status == "completed"
        assert second.overall_risk == "medium"
        assert second.summary == "Review completed successfully."

        stored_findings = await repository.get_findings(
            second.id
        )

        assert len(stored_findings) == 1
        assert stored_findings[0].title == "Recovered issue"
        assert stored_findings[0].file == "app/new.py"

    await engine.dispose()