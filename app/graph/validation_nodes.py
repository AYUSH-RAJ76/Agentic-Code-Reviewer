from __future__ import annotations

from app.agents.validation_agent import ValidationAgent


async def run_validation(state: dict) -> dict:
    repository_path = state.get("repository_path")

    if not repository_path:
        return {
            "validation": {
                "validation_passed": False,
                "errors": [
                    "Repository path is not available for validation."
                ],
            },
            "validation_output": (
                "Validation could not run because "
                "repository_path is missing."
            ),
        }

    print(
        "\n[LangGraph] 🧪 Running repository validation..."
    )

    agent = ValidationAgent()

    result = await agent.validate(
        repository_path=repository_path
    )

    print(
        "[LangGraph] 🧪 Validation completed: "
        f"{'PASSED' if result.validation_passed else 'FAILED'}"
    )

    return {
        "validation": result.model_dump(),
        "validation_output": result.output,
    }