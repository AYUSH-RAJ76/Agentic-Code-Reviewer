from __future__ import annotations

from pydantic import BaseModel, Field


class TestExecutionResult(BaseModel):
    command: list[str]
    exit_code: int
    passed: bool
    timed_out: bool
    stdout: str = Field(default="")
    stderr: str = Field(default="")
    __test__ = False
    @property
    def output(self) -> str:
        parts: list[str] = []

        if self.stdout.strip():
            parts.append(self.stdout.strip())

        if self.stderr.strip():
            parts.append(self.stderr.strip())

        return "\n".join(parts)


class StaticAnalysisResultModel(BaseModel):
    command: list[str]
    exit_code: int
    passed: bool
    timed_out: bool
    stdout: str = Field(default="")
    stderr: str = Field(default="")

    @property
    def output(self) -> str:
        parts: list[str] = []

        if self.stdout.strip():
            parts.append(self.stdout.strip())

        if self.stderr.strip():
            parts.append(self.stderr.strip())

        return "\n".join(parts)


class TypeCheckResultModel(BaseModel):
    command: list[str]
    exit_code: int
    passed: bool
    timed_out: bool
    stdout: str = Field(default="")
    stderr: str = Field(default="")

    @property
    def output(self) -> str:
        parts: list[str] = []

        if self.stdout.strip():
            parts.append(self.stdout.strip())

        if self.stderr.strip():
            parts.append(self.stderr.strip())

        return "\n".join(parts)


class ValidationResult(BaseModel):
    tests: TestExecutionResult | None = None
    static_analysis: StaticAnalysisResultModel | None = None
    type_check: TypeCheckResultModel | None = None

    validation_passed: bool = True
    errors: list[str] = Field(default_factory=list)

    @property
    def output(self) -> str:
        sections: list[str] = []

        if self.tests is not None:
            sections.append(
                "TEST RESULTS:\n" + self.tests.output
            )

        if self.static_analysis is not None:
            sections.append(
                "STATIC ANALYSIS:\n" + self.static_analysis.output
            )

        if self.type_check is not None:
            sections.append(
                "TYPE CHECK:\n" + self.type_check.output
            )

        if self.errors:
            sections.append(
                "VALIDATION ERRORS:\n"
                + "\n".join(self.errors)
            )

        return "\n\n".join(sections)