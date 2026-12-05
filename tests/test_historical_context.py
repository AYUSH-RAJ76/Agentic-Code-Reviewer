
import pytest
from sqlalchemy import delete

from app.graph.graph import retrieve_historical_context
from app.persistence.database import (
    AsyncSessionLocal,
    engine,
    init_db,
)
from app.persistence.models import Finding, Memory, Review


@pytest.mark.asyncio
async def test_retrieve_historical_context():
    try:
        await init_db()

        async with AsyncSessionLocal() as session:
            # Delete dependent rows before parent rows.
            # IMPORTANT: Run this test only against a dedicated test DB.
            await session.execute(delete(Finding))
            await session.execute(delete(Memory))
            await session.execute(delete(Review))
            await session.commit()

            # Create previous review.
            review = Review(
                owner="ayush",
                repo="demo",
                pull_number=10,
                head_sha="previous-sha",
                branch="feature/login",
                status="completed",
                overall_risk="high",
                summary="Previous review found a security issue.",
            )

            session.add(review)
            await session.flush()

            # Create finding linked to the review.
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

            # Create persistent memory.
            memory = Memory(
                owner="ayush",
                repo="demo",
                category="security",
                content=(
                    "Use parameterized SQL queries "
                    "in database access code."
                ),
                confidence=0.95,
            )
            session.add(memory)

            await session.commit()

        state = {
            "owner": "ayush",
            "repo": "demo",
            "pull_number": 10,
        }

        result = await retrieve_historical_context(state)

        assert "SQL injection risk" in result["historical_context"]
        assert "parameterized SQL" in result["memory_context"]

    finally:
        await engine.dispose()
