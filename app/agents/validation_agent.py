from __future__ import annotations

from pathlib import Path

from app.models.validation import (
    StaticAnalysisResultModel,
    TestExecutionResult,
    TypeCheckResultModel,
    ValidationResult,
)
from app.validation.static_analyzer import RuffAnalyzer
from app.validation.test_runner import TestRunner
from app.validation.type_checker import MypyTypeChecker


class ValidationAgent:
    def __init__(self) -> None:
        self.test_runner = TestRunner()
        self.static_analyzer = RuffAnalyzer()
        self.type_checker = MypyTypeChecker()

    async def validate(
        self,
        repository_path: str,
    ) -> ValidationResult:
        path = Path(repository_path)

        if not path.exists():
            return ValidationResult(
                validation_passed=False,
                errors=[
                    f"Repository path does not exist: {repository_path}"
                ],
            )

        errors: list[str] = []

        tests = None
        static_analysis = None
        type_check = None

        # ---------------------------------------------------------
        # 1. TESTS
        # ---------------------------------------------------------

        try:
            test_result = await self.test_runner.run_pytest(
                cwd=str(path)
            )

            tests = TestExecutionResult(
                command=test_result.command,
                exit_code=test_result.exit_code,
                passed=test_result.passed,
                timed_out=test_result.timed_out,
                stdout=test_result.stdout,
                stderr=test_result.stderr,
            )

        except Exception as exc:
            errors.append(
                f"Test execution failed to start: {exc}"
            )

        # ---------------------------------------------------------
        # 2. STATIC ANALYSIS
        # ---------------------------------------------------------

        try:
            analysis_result = await self.static_analyzer.run(
                cwd=str(path)
            )

            static_analysis = StaticAnalysisResultModel(
                command=analysis_result.command,
                exit_code=analysis_result.exit_code,
                passed=analysis_result.passed,
                timed_out=analysis_result.timed_out,
                stdout=analysis_result.stdout,
                stderr=analysis_result.stderr,
            )

        except Exception as exc:
            errors.append(
                f"Static analysis failed to start: {exc}"
            )

        # ---------------------------------------------------------
        # 3. TYPE CHECKING
        # ---------------------------------------------------------

        try:
            type_result = await self.type_checker.run(
                cwd=str(path)
            )

            type_check = TypeCheckResultModel(
                command=type_result.command,
                exit_code=type_result.exit_code,
                passed=type_result.passed,
                timed_out=type_result.timed_out,
                stdout=type_result.stdout,
                stderr=type_result.stderr,
            )

        except Exception as exc:
            errors.append(
                f"Type checking failed to start: {exc}"
            )

        # ---------------------------------------------------------
        # 4. FINAL VALIDATION STATUS
        # ---------------------------------------------------------

        validation_passed = True

        if tests is not None and not tests.passed:
            validation_passed = False

        if (
            static_analysis is not None
            and not static_analysis.passed
        ):
            validation_passed = False

        if type_check is not None and not type_check.passed:
            validation_passed = False

        if errors:
            validation_passed = False

        return ValidationResult(
            tests=tests,
            static_analysis=static_analysis,
            type_check=type_check,
            validation_passed=validation_passed,
            errors=errors,
        )