import json

from app.core.llm import LLMService
from app.models.review import ReviewResult


SYSTEM_PROMPT = """
You are a senior software engineer performing a GitHub pull request review.

Your job is to identify REAL and ACTIONABLE problems in the provided
pull request diff.

Look for:

1. Bugs and incorrect logic
2. Security vulnerabilities
3. Performance problems
4. Error handling problems
5. Incorrect edge-case handling
6. Breaking changes
7. Missing validation
8. Maintainability problems

Important rules:

- Only report issues supported by evidence in the diff.
- Do not invent problems.
- Do not complain about harmless stylistic preferences.
- Prefer fewer high-confidence findings over many speculative findings.
- Every finding must explain why it is a problem.
- Provide a concrete fix suggestion.
- Use the changed file path when possible.
- Use the changed line number when possible.

Return ONLY valid JSON.

The JSON must follow this structure:

{
    "summary": "short summary of the review",
    "overall_risk": "critical|high|medium|low|info",
    "findings": [
        {
            "severity": "critical|high|medium|low|info",
            "title": "short issue title",
            "file": "path/to/file.py",
            "line": 42,
            "description": "why this is a problem",
            "suggestion": "how to fix it",
            "confidence": 0.95
        }
    ]
}

If there are no meaningful issues:

{
    "summary": "No significant issues found.",
    "overall_risk": "info",
    "findings": []
}
"""


class PRReviewer:
    def __init__(self, llm: LLMService | None = None) -> None:
        self.llm = llm or LLMService()

    async def review_diff(self, diff: str) -> ReviewResult:
        if not diff.strip():
            raise ValueError("PR diff cannot be empty")

        user_prompt = f"""
Review the following GitHub pull request diff.

--- BEGIN PR DIFF ---

{diff}

--- END PR DIFF ---

Identify only real, actionable software engineering issues.
Prefer fewer high-confidence findings over speculative findings.
"""

        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": "code_review",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "summary": {
                            "type": "string"
                        },
                        "overall_risk": {
                            "type": "string",
                            "enum": [
                                "critical",
                                "high",
                                "medium",
                                "low",
                                "info"
                            ]
                        },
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
                                            "info"
                                        ]
                                    },
                                    "title": {
                                        "type": "string"
                                    },
                                    "file": {
                                        "type": "string"
                                    },
                                    "line": {
                                        "type": [
                                            "integer",
                                            "null"
                                        ]
                                    },
                                    "description": {
                                        "type": "string"
                                    },
                                    "suggestion": {
                                        "type": "string"
                                    },
                                    "confidence": {
                                        "type": "number",
                                        "minimum": 0,
                                        "maximum": 1
                                    }
                                },
                                "required": [
                                    "severity",
                                    "title",
                                    "file",
                                    "line",
                                    "description",
                                    "suggestion",
                                    "confidence"
                                ],
                                "additionalProperties": False
                            }
                        }
                    },
                    "required": [
                        "summary",
                        "overall_risk",
                        "findings"
                    ],
                    "additionalProperties": False
                }
            }
        }

        response = await self.llm.generate(
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.0,
            response_format=response_format,
        )

        try:
            data = json.loads(response)
        except json.JSONDecodeError as exc:
            raise ValueError(
                "LLM returned invalid JSON"
            ) from exc

        return ReviewResult.model_validate(data)