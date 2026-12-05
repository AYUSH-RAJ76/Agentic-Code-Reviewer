import pytest

from app.graph.graph import calculate_overall_risk
from app.models.review import ReviewFinding


def make_finding(severity: str) -> ReviewFinding:
    """Create a valid ReviewFinding for risk-scoring tests."""
    return ReviewFinding(
        severity=severity,
        title="Test finding",
        file="app/example.py",
        line=10,
        description="Finding created for risk-scoring tests",
        suggestion="Review and fix the issue",
        confidence=0.95,
    )


def test_no_findings_validation_passed_returns_info():
    result = calculate_overall_risk(
        findings=[],
        validation_failed=False,
    )

    assert result == "info"


def test_high_severity_finding_validation_passed_returns_high():
    findings = [make_finding("high")]

    result = calculate_overall_risk(
        findings=findings,
        validation_failed=False,
    )

    assert result == "high"


def test_medium_finding_and_test_failure_escalates_to_high():
    findings = [make_finding("medium")]

    result = calculate_overall_risk(
        findings=findings,
        validation_failed=True,
        validation_output="pytest failed: 1 failed",
    )

    assert result == "high"


def test_high_finding_and_test_failure_escalates_to_critical():
    findings = [make_finding("high")]

    result = calculate_overall_risk(
        findings=findings,
        validation_failed=True,
        validation_output="1 failed test",
    )

    assert result == "critical"


def test_critical_risk_does_not_exceed_critical():
    findings = [make_finding("critical")]

    result = calculate_overall_risk(
        findings=findings,
        validation_failed=True,
        validation_output="pytest failed: 1 failed",
    )

    assert result == "critical"


def test_ruff_only_failure_does_not_escalate_risk():
    findings = [make_finding("medium")]

    result = calculate_overall_risk(
        findings=findings,
        validation_failed=True,
        validation_output="Ruff failed: 3 linting errors",
    )

    assert result == "medium"


def test_validation_passed_does_not_escalate_risk():
    findings = [make_finding("medium")]

    result = calculate_overall_risk(
        findings=findings,
        validation_failed=False,
        validation_output="All tests passed",
    )

    assert result == "medium"


def test_multiple_findings_uses_highest_severity():
    findings = [
        make_finding("low"),
        make_finding("medium"),
        make_finding("high"),
    ]

    result = calculate_overall_risk(
        findings=findings,
        validation_failed=False,
    )

    assert result == "high"


def test_info_finding_with_test_failure_escalates_to_low():
    findings = [make_finding("info")]

    result = calculate_overall_risk(
        findings=findings,
        validation_failed=True,
        validation_output="pytest failed: 1 failed",
    )

    assert result == "low"


def test_no_findings_with_test_failure_escalates_to_low():
    result = calculate_overall_risk(
        findings=[],
        validation_failed=True,
        validation_output="pytest failed: 1 failed",
    )

    assert result == "low"