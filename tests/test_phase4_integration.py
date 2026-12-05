
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from app.graph import graph as graph_module
from app.graph import validation_nodes
from app.graph.repository_nodes import checkout_repository
from app.models.validation import ValidationResult


# ============================================================
# 1. VALIDATION NODE INTEGRATION
# ============================================================

def test_run_validation_success(monkeypatch, tmp_path):
    class FakeValidationAgent:
        async def validate(self, repository_path: str):
            return ValidationResult(
                validation_passed=True,
                errors=[],
            )

    monkeypatch.setattr(
        validation_nodes,
        "ValidationAgent",
        FakeValidationAgent,
    )

    result = asyncio.run(
        validation_nodes.run_validation(
            {"repository_path": str(tmp_path)}
        )
    )

    assert result["validation"]["validation_passed"] is True
    assert "validation_output" in result


def test_run_validation_failure(monkeypatch, tmp_path):
    class FakeValidationAgent:
        async def validate(self, repository_path: str):
            return ValidationResult(
                validation_passed=False,
                errors=["Tests failed"],
            )

    monkeypatch.setattr(
        validation_nodes,
        "ValidationAgent",
        FakeValidationAgent,
    )

    result = asyncio.run(
        validation_nodes.run_validation(
            {"repository_path": str(tmp_path)}
        )
    )

    assert result["validation"]["validation_passed"] is False
    assert "Tests failed" in result["validation_output"]


def test_run_validation_missing_repository_path():
    result = asyncio.run(
        validation_nodes.run_validation({})
    )

    assert result["validation"]["validation_passed"] is False
    assert result["validation"]["errors"]
    assert "repository_path" in result["validation_output"]


# ============================================================
# 2. REPOSITORY CHECKOUT NODE INTEGRATION
# ============================================================

def test_checkout_repository_node(monkeypatch, tmp_path):
    class FakeRepositoryCheckout:
        async def checkout(self, owner, repo, branch):
            assert owner == "test-owner"
            assert repo == "test-repo"
            assert branch == "main"

            return str(tmp_path)

    monkeypatch.setattr(
        "app.graph.repository_nodes.RepositoryCheckout",
        FakeRepositoryCheckout,
    )

    result = asyncio.run(
        checkout_repository(
            {
                "owner": "test-owner",
                "repo": "test-repo",
                "branch": "main",
            }
        )
    )

    assert result["repository_path"] == str(tmp_path)


# ============================================================
# 3. VALIDATION → RISK SCORER STATE INTEGRATION
# ============================================================

def test_validation_state_reaches_risk_scorer():
    validation_state = {
        "validation": {
            "validation_passed": False,
            "errors": ["Tests failed"],
        },
        "validation_output": "TEST RESULTS: 1 failed",
    }

    findings = [
        SimpleNamespace(severity="high")
    ]

    state = {
        **validation_state,
        "verified_findings": findings,
    }

    result = graph_module.run_risk_scorer(state)

    # Current scorer preserves severity-based risk.
    # Validation-aware LLM scoring is a later enhancement.
    assert result["overall_risk"] == "high"
    assert result["final_findings"] == findings


# ============================================================
# 4. GRAPH STRUCTURE INTEGRATION
# ============================================================

def test_review_graph_contains_phase4_nodes():
    compiled_graph = graph_module.review_graph

    graph_nodes = compiled_graph.get_graph().nodes

    assert "checkout_repository" in graph_nodes
    assert "run_validation" in graph_nodes
    assert "verifier" in graph_nodes
    assert "risk_scorer" in graph_nodes
    assert "final_review" in graph_nodes


def test_validation_runs_before_verifier_and_risk_scorer():
    compiled_graph = graph_module.review_graph

    edges = compiled_graph.get_graph().edges

    edge_pairs = {
        (edge.source, edge.target)
        for edge in edges
    }

    assert ("aggregate_findings", "run_validation") in edge_pairs
    assert ("run_validation", "verifier") in edge_pairs
    assert ("verifier", "risk_scorer") in edge_pairs
    assert ("risk_scorer", "final_review") in edge_pairs