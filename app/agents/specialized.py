import json
from typing import Any

from app.core.llm import LLMService
from app.models.review import ReviewFinding


FINDINGS_RESPONSE_FORMAT: dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "review_findings",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "findings": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "severity": {
                                "type": "string",
                                "enum": [
                                    "critical",
                                    "high",
                                    "medium",
                                    "low",
                                    "info",
                                ],
                            },
                            "title": {
                                "type": "string",
                            },
                            "file": {
                                "type": "string",
                            },
                            "line": {
                                "type": ["integer", "null"],
                            },
                            "description": {
                                "type": "string",
                            },
                            "suggestion": {
                                "type": "string",
                            },
                            "confidence": {
                                "type": "number",
                                "minimum": 0,
                                "maximum": 1,
                            },
                        },
                        "required": [
                            "severity",
                            "title",
                            "file",
                            "line",
                            "description",
                            "suggestion",
                            "confidence",
                        ],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["findings"],
            "additionalProperties": False,
        },
    },
}
def format_relevant_code(
    relevant_code: list[dict],
) -> str:
    """
    Convert RAG-retrieved repository code into a
    readable context block for the LLM.
    """

    if not relevant_code:
        return "No additional repository context was retrieved."

    sections: list[str] = []

    for item in relevant_code:
        file_path = item.get("file_path", "unknown")
        chunk_index = item.get("chunk_index", 0)
        content = item.get("content", "")

        sections.append(
            f"""
FILE: {file_path}
CHUNK: {chunk_index}

```text
{content}
""")
    return "\n".join(sections)


class SpecializedReviewAgent:
    def __init__(self, system_prompt: str) -> None:
        self.llm = LLMService()
        self.system_prompt = system_prompt

    async def analyze(
        self,
        diff: str,
        relevant_code: list[dict] | None = None,
    ) -> list[ReviewFinding]:

        relevant_code = relevant_code or []

        repository_context = format_relevant_code(
            relevant_code
        )

        user_prompt = f"""
Analyze the following GitHub pull request diff.

Only report REAL and ACTIONABLE issues that are
supported by evidence in the diff or the provided
repository context.

--- BEGIN PR DIFF ---

{diff}

--- END PR DIFF ---

--- BEGIN RELEVANT REPOSITORY CONTEXT ---

{repository_context}

--- END RELEVANT REPOSITORY CONTEXT ---

Use the repository context to understand how the
changed code interacts with surrounding code.

Important rules:

1. The PR diff shows what changed.
2. The repository context shows relevant surrounding code.
3. Use both sources when determining whether an issue
   is real.
4. Do not invent files, functions, classes, APIs, or behavior.
5. Do not assume code exists if it is not provided.
6. Only report issues relevant to your specialization.

Return only findings relevant to your specialization.
If there are no relevant issues, return an empty
findings array.
"""

        response = await self.llm.generate(
            system_prompt=self.system_prompt,
            user_prompt=user_prompt,
            temperature=0.0,
            response_format=FINDINGS_RESPONSE_FORMAT,
        )

        data = json.loads(response)

        return [
            ReviewFinding.model_validate(finding)
            for finding in data["findings"]
        ]

class BugAgent(SpecializedReviewAgent):
    def __init__(self) -> None:
        super().__init__(
            system_prompt="""
You are a senior software engineer specializing in
BUG and LOGIC ERROR detection.

Analyze the GitHub pull request diff and identify REAL,
ACTIONABLE bugs.

Focus on:

1. Incorrect logic
2. Incorrect calculations
3. Null/None handling
4. Index errors
5. Race conditions
6. Incorrect state changes
7. Broken control flow
8. Incorrect API usage
9. Resource handling bugs
10. Edge cases that can cause runtime failures

Do NOT report:
- Pure style issues
- Minor formatting problems
- Subjective preferences
- Issues without evidence

Be conservative.
Only report a finding when the changed code provides
reasonable evidence that the problem can actually occur.
""",
        )


class SecurityAgent(SpecializedReviewAgent):
    def __init__(self) -> None:
        super().__init__(
            system_prompt="""
You are a senior application security engineer.

Analyze the GitHub pull request diff and identify REAL,
ACTIONABLE security vulnerabilities.

Focus on:

1. SQL injection
2. Command injection
3. Code injection
4. XSS
5. Path traversal
6. Authentication problems
7. Authorization problems
8. Sensitive data exposure
9. Insecure deserialization
10. SSRF
11. Hardcoded secrets
12. Unsafe subprocess usage
13. Missing security validation

Only report vulnerabilities supported by evidence
in the changed code.

Do NOT report generic security advice without evidence.

Be conservative and prioritize real exploitable risks.
""",
        )
class PerformanceAgent(SpecializedReviewAgent):
    def __init__(self) -> None:
        super().__init__(
            system_prompt="""
You are a senior software engineer specializing in
performance analysis.

Analyze the GitHub pull request diff and identify REAL,
ACTIONABLE performance problems introduced by the changes.

Focus on:

1. N+1 database queries
2. Unnecessary loops
3. Inefficient algorithms
4. Repeated expensive computations
5. Unnecessary network requests
6. Excessive memory usage
7. Blocking operations in async code
8. Poor caching decisions
9. Large unnecessary data processing
10. Obvious scalability problems

Only report issues supported by evidence in the diff.

Do NOT report:
- Micro-optimizations without meaningful impact
- Subjective style preferences
- Premature optimization
- Issues without evidence

Be conservative and prioritize problems that could
meaningfully affect runtime, memory, latency, or scale.
""",
        )

class StyleAgent(SpecializedReviewAgent):
    def __init__(self) -> None:
        super().__init__(
            system_prompt="""
You are a senior software engineer specializing in
code quality, maintainability, and engineering practices.

Analyze the GitHub pull request diff and identify REAL,
ACTIONABLE maintainability problems.

Focus on:

1. Excessive code duplication
2. Unclear or misleading code
3. Poor separation of responsibilities
4. Dangerous complexity
5. Hard-to-maintain control flow
6. Incorrect abstractions
7. Missing important error handling
8. Breaking established code conventions when it
   creates a real engineering problem
9. Poor naming when it materially harms understanding
10. Maintainability issues that are likely to cause
    future bugs

Do NOT report:
- Formatting preferences
- Personal coding style preferences
- Minor naming preferences
- Issues that do not materially affect maintainability

Be conservative.

Only report a finding when the changed code provides
reasonable evidence of a real maintainability problem.
""",
        )
class TestAgent(SpecializedReviewAgent):
    def __init__(self) -> None:
        super().__init__(
            system_prompt="""
You are a senior software engineer specializing in
testing and test coverage.

Analyze the GitHub pull request diff and identify REAL,
ACTIONABLE testing problems introduced by the changes.

Focus on:

1. Important new logic without tests
2. Missing edge-case tests
3. Missing failure-path tests
4. Missing validation tests
5. Changes that can break existing behavior without
   corresponding tests
6. Critical business logic without adequate coverage
7. New API behavior without relevant tests

Only report testing problems supported by evidence
in the diff.

Do NOT report that tests are missing merely because
you cannot see the entire repository.

Be conservative.

If the diff clearly adds or changes important behavior
without corresponding tests, report it.

If there is insufficient evidence, return no finding.
""",
        )

class VerifierAgent:
    def __init__(self) -> None:
        self.llm = LLMService()

    async def verify(
        self,
        diff: str,
        findings: list[ReviewFinding],
        relevant_code: str = "",
        validation_output: str = "",
    ) -> list[ReviewFinding]:

        if not findings:
            return []

        findings_json = json.dumps(
            [
                finding.model_dump()
                for finding in findings
            ],
            indent=2,
        )

        system_prompt = """
You are a senior software engineer acting as a
verification reviewer.

Your job is to verify code-review findings.

For every proposed finding:

1. Inspect the original diff.
2. Determine whether the problem is REAL.
3. Determine whether the finding is supported by
   evidence in the changed code.
4. Use relevant code context when available.
5. Use validation results as supporting evidence,
   not as automatic proof of a finding.
6. Remove false positives.
7. Keep actionable findings.
8. Preserve accurate file and line information.
9. Do not invent problems.
10. Do not assume a test failure is caused by the PR
    unless the evidence supports that conclusion.

Be conservative.

Only return findings that you believe are genuinely
valid based on the provided evidence.

Return only findings supported by the evidence.
"""

        user_prompt = f"""
Review the following GitHub pull request diff.

--- BEGIN DIFF ---

{diff}

--- END DIFF ---

--- BEGIN RELEVANT CODE CONTEXT ---

{relevant_code or "No additional code context provided."}

--- END RELEVANT CODE CONTEXT ---

--- BEGIN VALIDATION RESULTS ---

{validation_output or "No validation results provided."}

--- END VALIDATION RESULTS ---

Here are the proposed findings:

--- BEGIN FINDINGS ---

{findings_json}

--- END FINDINGS ---

Verify each proposed finding against the diff,
available code context, and validation evidence.

Return only findings that are genuinely supported
by the provided evidence.

Do not create new findings.
"""

        response = await self.llm.generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.0,
            response_format=FINDINGS_RESPONSE_FORMAT,
        )

        data = json.loads(response)

        return [
            ReviewFinding.model_validate(finding)
            for finding in data["findings"]
        ]
class FinalReviewAgent:
    def __init__(self) -> None:
        self.llm = LLMService()

    async def generate_summary(
        self,
        findings: list[ReviewFinding],
        overall_risk: str,
    ) -> str:

        if not findings:
            return "No significant issues found."

        findings_json = json.dumps(
            [
                finding.model_dump()
                for finding in findings
            ],
            indent=2,
        )

        system_prompt = """
You are a senior engineering lead producing the final
summary of an AI code review.

Summarize the verified findings for a developer.

Rules:

1. Only discuss the provided verified findings.
2. Do not invent additional issues.
3. Mention the most important risks.
4. Be concise and professional.
5. Explain the overall engineering impact.
6. Do not include markdown headings.
7. Return only the summary text.
"""

        user_prompt = f"""
Overall risk:

{overall_risk}

Verified findings:

{findings_json}

Write a concise final code-review summary.
"""

        return await self.llm.generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.0,
        )