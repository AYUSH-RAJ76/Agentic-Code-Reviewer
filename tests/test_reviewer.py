import pytest

from app.agents.reviewer import PRReviewer


@pytest.mark.asyncio
async def test_reviewer_returns_valid_result():
    reviewer = PRReviewer()

    diff = """
diff --git a/app/example.py b/app/example.py
index 123..456 100644
--- a/app/example.py
+++ b/app/example.py
@@ -1,3 +1,6 @@
 def divide(a, b):
+    result = a / b
+    return result
+
     return a / b
"""

    result = await reviewer.review_diff(diff)

    assert result.summary
    assert result.overall_risk in {
        "critical",
        "high",
        "medium",
        "low",
        "info",
    }

    assert isinstance(result.findings, list)