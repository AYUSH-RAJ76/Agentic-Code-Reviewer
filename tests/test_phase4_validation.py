from __future__ import annotations

import sys

import pytest

from app.agents.validation_agent import ValidationAgent
from app.models.validation import (
    StaticAnalysisResultModel,
    TestExecutionResult,
    TypeCheckResultModel,
    ValidationResult,
)
from app.validation.static_analyzer import RuffAnalyzer
from app.validation.test_runner import TestRunner
from app.validation.type_checker import MypyTypeChecker


@pytest.mark.asyncio
async def test_test_runner_success(tmp_path):
    runner = TestRunner()

    result = await runner.run(
        command=[
            sys.executable,
            "-c",
            "print('tests passed')",
        ],
        cwd=str(tmp_path),
    )

    assert result.passed is True
    assert result.exit_code == 0
    assert result.timed_out is False
    assert "tests passed" in result.stdout


@pytest.mark.asyncio
async def test_test_runner_failure(tmp_path):
    runner = TestRunner()

    result = await runner.run(
        command=[
            sys.executable,
            "-c",
            "raise SystemExit(1)",
        ],
        cwd=str(tmp_path),
    )

    assert result.passed is False
    assert result.exit_code == 1
    assert result.timed_out is False


def test_test_execution_result_output():
    result = TestExecutionResult(
        command=["pytest"],
        exit_code=1,
        passed=False,
        timed_out=False,
        stdout="test failed",
        stderr="error",
    )

    assert "test failed" in result.output
    assert "error" in result.output


def test_static_analysis_result_model():
    result = StaticAnalysisResultModel(
        command=["ruff", "check", "."],
        exit_code=0,
        passed=True,
        timed_out=False,
        stdout="All checks passed!",
        stderr="",
    )

    assert result.passed is True
    assert "All checks passed!" in result.output


def test_type_check_result_model():
    result = TypeCheckResultModel(
        command=["mypy", "."],
        exit_code=0,
        passed=True,
        timed_out=False,
        stdout="Success: no issues found",
        stderr="",
    )

    assert result.passed is True
    assert "Success" in result.output


def test_validation_result():
    tests = TestExecutionResult(
        command=["pytest"],
        exit_code=0,
        passed=True,
        timed_out=False,
    )

    static_analysis = StaticAnalysisResultModel(
        command=["ruff"],
        exit_code=0,
        passed=True,
        timed_out=False,
    )

    type_check = TypeCheckResultModel(
        command=["mypy"],
        exit_code=0,
        passed=True,
        timed_out=False,
    )

    result = ValidationResult(
        tests=tests,
        static_analysis=static_analysis,
        type_check=type_check,
        validation_passed=True,
    )

    assert result.validation_passed is True


@pytest.mark.asyncio
async def test_ruff_analyzer(tmp_path):
    analyzer = RuffAnalyzer()

    result = await analyzer.run(
        cwd=str(tmp_path)
    )

    assert result.passed is True
    assert result.exit_code == 0


@pytest.mark.asyncio
async def test_mypy_type_checker(tmp_path):
    checker = MypyTypeChecker()

    result = await checker.run(
        cwd=str(tmp_path)
    )

    assert result.passed is True
    assert result.exit_code == 0


@pytest.mark.asyncio
async def test_validation_agent_missing_repository():
    agent = ValidationAgent()

    result = await agent.validate(
        repository_path="this/path/does/not/exist"
    )

    assert result.validation_passed is False
    assert len(result.errors) == 1