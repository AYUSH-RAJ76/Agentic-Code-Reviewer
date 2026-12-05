import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.persistence.database import AsyncSessionLocal, init_db
from app.persistence.repositories import ReviewRepository


@pytest.mark.asyncio
async def test_dashboard_overview_and_review_detail():
    await init_db()
    async with AsyncSessionLocal() as session:
        repository = ReviewRepository(session)
        review = await repository.save_review(
            owner="dashboard-owner",
            repo="dashboard-repo",
            pull_number=3,
            head_sha="dashboard-sha",
            branch="main",
            status="completed",
            overall_risk="high",
            summary="One security finding.",
            findings=[],
        )
        await repository.commit()
        review_id = review.id

    client = TestClient(app)
    overview = client.get("/api/dashboard/overview")
    assert overview.status_code == 200
    assert overview.json()["total_reviews"] >= 1

    detail = client.get(f"/api/dashboard/reviews/{review_id}")
    assert detail.status_code == 200
    assert detail.json()["review"]["repo"] == "dashboard-repo"
