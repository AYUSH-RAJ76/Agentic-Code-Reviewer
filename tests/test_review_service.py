import pytest

from app.models.review import ReviewResult
from app.services.review_service import ReviewService


class FakeGitHubClient:
    async def get_pull_request_diff(
        self,
        owner: str,
        repo: str,
        pull_number: int,
    ) -> str:
        return """
diff --git a/app/example.py b/app/example.py
index 123..456 100644
--- a/app/example.py
+++ b/app/example.py
@@ -1,3 +1,5 @@
 def divide(a, b):
+    result = a / b
+    return result
     return a / b
"""


class FakeReviewer:
    async def review_diff(self, diff: str) -> ReviewResult:
        assert "def divide" in diff

        return ReviewResult(
            summary="Duplicate return statement creates dead code.",
            overall_risk="low",
            findings=[
                {
                    "severity": "low",
                    "title": "Dead code after return statement",
                    "file": "app/example.py",
                    "line": 4,
                    "description": "The second return statement is unreachable.",
                    "suggestion": "Remove the duplicate return statement.",
                    "confidence": 0.97,
                }
            ],
        )


@pytest.mark.asyncio
async def test_review_pull_request():
    service = ReviewService(
        github_client=FakeGitHubClient(),
        reviewer=FakeReviewer(),
    )

    result = await service.review_pull_request(
        owner="test-owner",
        repo="test-repo",
        pull_number=1,
    )

    assert isinstance(result, ReviewResult)
    assert result.overall_risk == "low"
    assert len(result.findings) == 1
    assert result.findings[0].title == "Dead code after return statement"