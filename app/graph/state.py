from typing import TypedDict

from app.models.review import ReviewFinding


class ReviewState(TypedDict, total=False):
    owner: str
    repo: str
    pull_number: int
    github_client: object

    pr_data: dict
    diff: str
    changed_files: list[str]
    branch: str

    relevant_code: list[dict]
    historical_context: list[dict]

    bug_findings: list[ReviewFinding]
    security_findings: list[ReviewFinding]
    performance_findings: list[ReviewFinding]
    style_findings: list[ReviewFinding]
    test_findings: list[ReviewFinding]

    all_findings: list[ReviewFinding]
    verified_findings: list[ReviewFinding]
    final_findings: list[ReviewFinding]

    summary: str
    overall_risk: str

    validation: dict
    validation_output: str
    repository_path: str
    historical_context: str
    memory_context: str
