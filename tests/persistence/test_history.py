from sqlalchemy import delete

from app.persistence.database import (
    AsyncSessionLocal,
    Base,
    engine,
    init_db,
)
from app.persistence.history import (
    ReviewHistoryService,
    build_historical_context,
)
from app.persistence.models import Finding, Review


async def setup_database():
    await init_db()

    async with AsyncSessionLocal() as session:
        await session.execute(delete(Finding))
        await session.execute(delete(Review))
        await session.commit()


async def teardown_database():
    await engine.dispose()


async def create_review(
    owner: str,
    repo: str,
    pull_number: int,
    head_sha: str,
    branch: str,
    status: str = "completed",
    risk: str = "medium",
    summary: str = "Review completed.",
) -> int:

    async with AsyncSessionLocal() as session:

        review = Review(
            owner=owner,
            repo=repo,
            pull_number=pull_number,
            head_sha=head_sha,
            branch=branch,
            status=status,
            overall_risk=risk,
            summary=summary,
        )

        session.add(review)

        await session.commit()
        await session.refresh(review)

        return review.id


async def test_get_recent_reviews():

    await setup_database()

    try:
        await create_review(
            owner="ayush",
            repo="demo",
            pull_number=1,
            head_sha="sha-1",
            branch="main",
        )

        await create_review(
            owner="ayush",
            repo="demo",
            pull_number=2,
            head_sha="sha-2",
            branch="main",
        )

        async with AsyncSessionLocal() as session:

            service = ReviewHistoryService(session)

            reviews = await service.get_recent_reviews(
                owner="ayush",
                repo="demo",
                limit=5,
            )

            assert len(reviews) == 2
            assert reviews[0].repo == "demo"

    finally:
        await teardown_database()


async def test_get_branch_history():

    await setup_database()

    try:
        await create_review(
            owner="ayush",
            repo="demo",
            pull_number=1,
            head_sha="sha-main",
            branch="main",
        )

        await create_review(
            owner="ayush",
            repo="demo",
            pull_number=2,
            head_sha="sha-feature",
            branch="feature/login",
        )

        async with AsyncSessionLocal() as session:

            service = ReviewHistoryService(session)

            reviews = await service.get_branch_history(
                owner="ayush",
                repo="demo",
                branch="feature/login",
            )

            assert len(reviews) == 1
            assert reviews[0].branch == "feature/login"

    finally:
        await teardown_database()


async def test_get_pr_history():

    await setup_database()

    try:
        await create_review(
            owner="ayush",
            repo="demo",
            pull_number=10,
            head_sha="sha-1",
            branch="feature",
        )

        await create_review(
            owner="ayush",
            repo="demo",
            pull_number=10,
            head_sha="sha-2",
            branch="feature",
        )

        await create_review(
            owner="ayush",
            repo="demo",
            pull_number=11,
            head_sha="sha-3",
            branch="main",
        )

        async with AsyncSessionLocal() as session:

            service = ReviewHistoryService(session)

            reviews = await service.get_pr_history(
                owner="ayush",
                repo="demo",
                pull_number=10,
            )

            assert len(reviews) == 2

            for review in reviews:
                assert review.pull_number == 10

    finally:
        await teardown_database()


async def test_get_previous_review():

    await setup_database()

    try:
        await create_review(
            owner="ayush",
            repo="demo",
            pull_number=20,
            head_sha="abc123",
            branch="feature",
        )

        async with AsyncSessionLocal() as session:

            service = ReviewHistoryService(session)

            review = await service.get_previous_review(
                owner="ayush",
                repo="demo",
                pull_number=20,
                head_sha="abc123",
            )

            assert review is not None
            assert review.head_sha == "abc123"

    finally:
        await teardown_database()


async def test_previous_review_not_found():

    await setup_database()

    try:
        async with AsyncSessionLocal() as session:

            service = ReviewHistoryService(session)

            review = await service.get_previous_review(
                owner="ayush",
                repo="demo",
                pull_number=99,
                head_sha="does-not-exist",
            )

            assert review is None

    finally:
        await teardown_database()


async def test_build_historical_context():

    await setup_database()

    try:
        async with AsyncSessionLocal() as session:

            review = Review(
                owner="ayush",
                repo="demo",
                pull_number=1,
                head_sha="abc123",
                branch="feature/login",
                status="completed",
                overall_risk="high",
                summary="Found a security issue.",
            )

            session.add(review)

            await session.flush()

            finding = Finding(
                review_id=review.id,
                severity="high",
                title="SQL injection risk",
                file="app/db.py",
                line=42,
                description="Potential SQL injection.",
                suggestion="Use parameterized queries.",
                confidence=0.95,
            )

            session.add(finding)

            await session.commit()

            await session.refresh(review)

            # Explicitly load findings.
            service = ReviewHistoryService(session)

            reviews = await service.get_recent_reviews(
                owner="ayush",
                repo="demo",
            )

            context = build_historical_context(
                reviews
            )

            assert "ayush/demo" in context
            assert "#1" in context
            assert "abc123" in context
            assert "high" in context
            assert "SQL injection risk" in context
            assert "app/db.py:42" in context

    finally:
        await teardown_database()