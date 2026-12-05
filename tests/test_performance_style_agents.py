import pytest

from app.agents.specialized import (
    PerformanceAgent,
    StyleAgent,
)


PERFORMANCE_DIFF = """
diff --git a/app/users.py b/app/users.py
index 111..222 100644
--- a/app/users.py
+++ b/app/users.py
@@ -1,5 +1,10 @@
 def get_users(user_ids, db):
+    users = []
+
+    for user_id in user_ids:
+        user = db.query(
+            f"SELECT * FROM users WHERE id = {user_id}"
+        )
+        users.append(user)
+
     return users
"""


STYLE_DIFF = """
diff --git a/app/service.py b/app/service.py
index 111..222 100644
--- a/app/service.py
+++ b/app/service.py
@@ -1,5 +1,15 @@
 def process_user(user):
+    if user:
+        if user.get("active"):
+            if user.get("verified"):
+                if user.get("subscription"):
+                    if user.get("payment"):
+                        if user.get("country"):
+                            if user.get("age"):
+                                return "process"
+
+    return "skip"
"""


@pytest.mark.asyncio
async def test_performance_agent_detects_n_plus_one():
    agent = PerformanceAgent()

    findings = await agent.analyze(
        PERFORMANCE_DIFF,
    )

    assert len(findings) >= 1

    text = " ".join(
        (
            finding.title
            + " "
            + finding.description
        ).lower()
        for finding in findings
    )

    assert (
        "n+1" in text
        or "database" in text
        or "query" in text
        or "loop" in text
    )


@pytest.mark.asyncio
async def test_style_agent_detects_complexity():
    agent = StyleAgent()

    findings = await agent.analyze(
        STYLE_DIFF,
    )

    assert len(findings) >= 1

    text = " ".join(
        (
            finding.title
            + " "
            + finding.description
        ).lower()
        for finding in findings
    )

    assert (
        "complex" in text
        or "nested" in text
        or "maintain" in text
        or "readab" in text
    )