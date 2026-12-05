import pytest

from app.graph.graph import review_graph


class FakeGitHubClient:
    async def get_pull_request(
        self,
        owner: str,
        repo: str,
        pull_number: int,
    ) -> dict:
        return {
            "number": pull_number,
            "title": "Test pull request",
            "state": "open",
        }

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
@@ -1,2 +1,5 @@
+import subprocess
+
 def divide(a, b):
+    result = a / 0
+    subprocess.run(user_input, shell=True)
     return result
"""


class FakeBugAgent:
    async def analyze(self, diff: str):
        assert "a / 0" in diff
        return []


class FakeSecurityAgent:
    async def analyze(self, diff: str):
        assert "shell=True" in diff
        return []


class FakePerformanceAgent:
    async def analyze(self, diff: str):
        assert "def divide" in diff
        return []


class FakeStyleAgent:
    async def analyze(self, diff: str):
        assert "def divide" in diff
        return []
class FakeTestAgent:
    async def analyze(self, diff: str):
        assert "def divide" in diff
        return []


class FakeVerifierAgent:
    async def verify(
        self,
        diff: str,
        findings,
    ):
        assert "def divide" in diff
        return findings


@pytest.mark.asyncio
async def test_review_graph_runs_all_agents(
    monkeypatch,
):
    from app.graph import graph as graph_module

    monkeypatch.setattr(
        graph_module,
        "GitHubClient",
        FakeGitHubClient,
    )

    monkeypatch.setattr(
        graph_module,
        "BugAgent",
        FakeBugAgent,
    )

    monkeypatch.setattr(
        graph_module,
        "SecurityAgent",
        FakeSecurityAgent,
    )

    monkeypatch.setattr(
        graph_module,
        "PerformanceAgent",
        FakePerformanceAgent,
    )

    monkeypatch.setattr(
        graph_module,
        "StyleAgent",
        FakeStyleAgent,
    )
    monkeypatch.setattr(
    graph_module,
    "TestAgent",
    FakeTestAgent,
    )

    monkeypatch.setattr(
    graph_module,
    "VerifierAgent",
    FakeVerifierAgent,
)

    state = {
        "owner": "AYUSH-RAJ76",
        "repo": "dynamic-pricing-engine",
        "pull_number": 1,
    }

    result = await review_graph.ainvoke(state)

    # GitHub data
    assert result["pr_data"]["number"] == 1
    assert result["pr_data"]["title"] == "Test pull request"
    assert "def divide" in result["diff"]

    # All four agents executed
    assert "bug_findings" in result
    assert "security_findings" in result
    assert "performance_findings" in result
    assert "style_findings" in result

    assert result["bug_findings"] == []
    assert result["security_findings"] == []
    assert result["performance_findings"] == []
    assert result["style_findings"] == []
    assert result["test_findings"] == []
    assert result["verified_findings"] == []