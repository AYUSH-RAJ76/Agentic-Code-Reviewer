import inspect

from langgraph.graph import END, START, StateGraph

from app.models.review import ReviewFinding
from app.agents.specialized import (
    BugAgent,
    FinalReviewAgent,
    PerformanceAgent,
    SecurityAgent,
    StyleAgent,
    TestAgent,
    VerifierAgent,
)
from app.github.client import GitHubClient
from app.graph.rag_nodes import (
    index_repository,
    retrieve_historical_context as retrieve_rag_historical_context,
    retrieve_relevant_code,
)
from app.persistence.database import AsyncSessionLocal
from app.persistence.history import (
    ReviewHistoryService,
    build_historical_context,
)
from app.persistence.memory import PersistentMemoryService
from app.graph.state import ReviewState
from app.graph.repository_nodes import checkout_repository
from app.graph.validation_nodes import run_validation


# ============================================================
# AGENT COMPATIBILITY HELPERS
# ============================================================

async def analyze_agent_with_context(
    agent,
    diff: str,
    relevant_code: list[dict],
    historical_context: str = "",
):
    """
    Run an agent with repository context when supported.

    Phase 6.6 adds persistent review history and engineering
    memory to the context. Newer agents can receive the
    ``historical_context`` argument directly. Older agents that
    only accept ``relevant_code`` still receive the persistent
    context through a synthetic context document, so existing
    agent implementations remain compatible.
    """

    analyze_method = agent.analyze

    parameters = inspect.signature(
        analyze_method
    ).parameters

    kwargs = {
        "diff": diff,
    }

    if "relevant_code" in parameters:
        context_documents = list(relevant_code)

        if historical_context.strip():
            context_documents.append(
                {
                    "file_path": "__persistent_review_context__",
                    "chunk_index": 0,
                    "content": historical_context,
                }
            )

        kwargs["relevant_code"] = context_documents

    if "historical_context" in parameters:
        kwargs["historical_context"] = historical_context

    return await analyze_method(**kwargs)


async def verify_findings_with_context(
    verifier,
    diff: str,
    findings: list[ReviewFinding],
    relevant_code: list[dict],
    validation_output: str = "",
    historical_context: str = "",
):
    """
    Run the verifier with RAG, validation, and persistent context.

    Compatibility is preserved for older verifier test doubles
    that only accept ``diff`` and ``findings``.
    """

    verify_method = verifier.verify
    parameters = inspect.signature(verify_method).parameters

    kwargs = {
        "diff": diff,
        "findings": findings,
    }

    if "relevant_code" in parameters:
        context_documents = list(relevant_code)

        if historical_context.strip():
            context_documents.append(
                {
                    "file_path": "__persistent_review_context__",
                    "chunk_index": 0,
                    "content": historical_context,
                }
            )

        kwargs["relevant_code"] = context_documents

    if "historical_context" in parameters:
        kwargs["historical_context"] = historical_context

    if "validation_output" in parameters:
        kwargs["validation_output"] = validation_output

    return await verify_method(**kwargs)


# ============================================================
# PERSISTENT HISTORY + MEMORY
# ============================================================

def _context_to_text(value) -> str:
    """
    Normalize historical-context values from older RAG/test
    implementations into a string.

    Some existing RAG paths/tests may return a list of context
    documents instead of a single string. Phase 6.6 needs a
    string because it combines multiple context sources.
    """
    if value is None:
        return ""

    if isinstance(value, str):
        return value

    if isinstance(value, list):
        parts: list[str] = []

        for item in value:
            if isinstance(item, str):
                if item.strip():
                    parts.append(item)
                continue

            if isinstance(item, dict):
                content = item.get("content")

                if content is not None:
                    content_text = _context_to_text(content)

                    if content_text.strip():
                        file_path = item.get(
                            "file_path",
                            "repository-context",
                        )

                        parts.append(
                            f"FILE: {file_path}\n"
                            f"{content_text}"
                        )
                    continue

            item_text = str(item)

            if item_text.strip():
                parts.append(item_text)

        return "\n\n".join(parts)

    return str(value)


async def retrieve_historical_context(
    state: ReviewState,
) -> ReviewState:
    """
    Combine Phase 3 RAG history with Phase 6 persistent history
    and repository-specific engineering memories.

    The existing RAG historical context remains the first source.
    Persistent storage is then queried using the current repository
    and pull request so previous reviews and saved engineering
    knowledge become available to the review agents.
    """

    print(
        "\n[LangGraph] Retrieving historical context..."
    )

    rag_result = await retrieve_rag_historical_context(state)

    rag_context = _context_to_text(
        rag_result.get(
            "historical_context",
            "",
        )
    )

    owner = state["owner"]
    repo = state["repo"]
    pull_number = state["pull_number"]

    persistent_history_context = (
        "No persistent review history is available."
    )

    memory_context = (
        "No persistent engineering memories are available."
    )

    try:
        async with AsyncSessionLocal() as session:
            history_service = ReviewHistoryService(
                session
            )

            reviews = await history_service.get_pr_history(
                owner=owner,
                repo=repo,
                pull_number=pull_number,
                limit=5,
            )

            if not reviews:
                reviews = await history_service.get_recent_reviews(
                    owner=owner,
                    repo=repo,
                    limit=5,
                )

            persistent_history_context = _context_to_text(
                build_historical_context(reviews)
            )

            memory_service = PersistentMemoryService(
                session
            )

            memory_context = _context_to_text(
                await memory_service.build_memory_context(
                    owner=owner,
                    repo=repo,
                    limit=10,
                )
            )

    except Exception as exc:
        # Persistence should not make the existing RAG review path
        # unusable when the database is temporarily unavailable or
        # has not been initialized in a local/test environment.
        print(
            "[LangGraph] Persistent context unavailable: "
            f"{exc}"
        )

    sections: list[str] = []

    if rag_context.strip():
        sections.append(
            "=== RAG HISTORICAL CONTEXT ===\n"
            f"{rag_context}"
        )

    if persistent_history_context.strip():
        sections.append(
            "=== PERSISTENT REVIEW HISTORY ===\n"
            f"{persistent_history_context}"
        )

    if memory_context.strip():
        sections.append(
            "=== PERSISTENT ENGINEERING MEMORY ===\n"
            f"{memory_context}"
        )

    combined_context = "\n\n".join(sections)

    if not combined_context:
        combined_context = (
            "No historical or persistent repository context is available."
        )

    print(
        "[LangGraph] Historical context assembled: "
        f"{len(combined_context)} characters"
    )

    return {
        "historical_context": combined_context,
        "memory_context": memory_context,
    }


# ============================================================
# LOAD PULL REQUEST
# ============================================================

async def load_pull_request(
    state: ReviewState,
) -> ReviewState:
    print("\n[LangGraph] Loading pull request...")

    github = GitHubClient()

    owner = state["owner"]
    repo = state["repo"]
    pull_number = state["pull_number"]

    # --------------------------------------------------------
    # Get PR information
    # --------------------------------------------------------

    pr_data = await github.get_pull_request(
        owner=owner,
        repo=repo,
        pull_number=pull_number,
    )

    # --------------------------------------------------------
    # Get PR diff
    # --------------------------------------------------------

    diff = await github.get_pull_request_diff(
        owner=owner,
        repo=repo,
        pull_number=pull_number,
    )

    if not diff.strip():
        raise ValueError(
            "Pull request contains an empty diff"
        )

    # --------------------------------------------------------
    # Get changed files
    # --------------------------------------------------------
    #
    # Real GitHubClient:
    #     Uses get_changed_files()
    #
    # Existing test FakeGitHubClient:
    #     May not have get_changed_files()
    #
    # Therefore, use the GitHub API method when available,
    # otherwise extract file paths from the diff.
    # --------------------------------------------------------

    changed_files: list[str] = []

    get_changed_files = getattr(
        github,
        "get_changed_files",
        None,
    )

    if get_changed_files is not None:

        changed_file_data = await get_changed_files(
            owner=owner,
            repo=repo,
            pull_number=pull_number,
        )

        changed_files = [
            file_data.get("filename", "")
            for file_data in changed_file_data
            if file_data.get("filename")
        ]

    else:

        # ----------------------------------------------------
        # Fallback: extract changed files from unified diff
        # ----------------------------------------------------

        for line in diff.splitlines():

            if not line.startswith("diff --git "):
                continue

            parts = line.split()

            if len(parts) < 4:
                continue

            old_path = parts[2]
            new_path = parts[3]

            # Prefer the new file path.
            if new_path.startswith("b/"):
                file_path = new_path[2:]

            elif old_path.startswith("a/"):
                file_path = old_path[2:]

            else:
                file_path = new_path

            if file_path not in changed_files:
                changed_files.append(file_path)

    # --------------------------------------------------------
    # Determine base branch
    # --------------------------------------------------------

    branch = (
        pr_data.get("base", {})
        .get("ref", "main")
    )

    # --------------------------------------------------------
    # Logging
    # --------------------------------------------------------

    print(
        f"[LangGraph] Loaded PR #{pull_number}: "
        f"{pr_data.get('title', 'Unknown')}"
    )

    print(
        f"[LangGraph] Diff length: "
        f"{len(diff)} characters"
    )

    print(
        f"[LangGraph] Changed files: "
        f"{len(changed_files)}"
    )

    print(
        f"[LangGraph] Base branch: "
        f"{branch}"
    )

    # --------------------------------------------------------
    # Return updated state
    # --------------------------------------------------------

    return {
        "pr_data": pr_data,
        "diff": diff,
        "changed_files": changed_files,
        "branch": branch,
        # Keep the client available to downstream nodes. This avoids creating
        # a second client and lets tests/integrations inject a safe fake.
        "github_client": github,
    }


# ============================================================
# ANALYZE CONTEXT
# ============================================================

def analyze_context(
    state: ReviewState,
) -> ReviewState:
    print(
        "[LangGraph] Analyzing PR context..."
    )

    diff = state.get(
        "diff",
        "",
    )

    if not diff.strip():
        raise ValueError(
            "No PR diff available"
        )

    print(
        f"[LangGraph] Repository: "
        f"{state['owner']}/{state['repo']}"
    )

    print(
        f"[LangGraph] PR: "
        f"#{state['pull_number']}"
    )

    return {}


# ============================================================
# BUG AGENT
# ============================================================

async def run_bug_agent(
    state: ReviewState,
) -> ReviewState:
    print(
        "\n[LangGraph] 🐛 Bug Agent working..."
    )

    agent = BugAgent()

    findings = await analyze_agent_with_context(
        agent=agent,
        diff=state["diff"],
        relevant_code=state.get(
            "relevant_code",
            [],
        ),
        historical_context=state.get(
            "historical_context",
            "",
        ),
    )

    print(
        f"[LangGraph] Bug Agent found "
        f"{len(findings)} finding(s)"
    )

    return {
        "bug_findings": findings,
    }


# ============================================================
# SECURITY AGENT
# ============================================================

async def run_security_agent(
    state: ReviewState,
) -> ReviewState:
    print(
        "\n[LangGraph] 🔐 Security Agent working..."
    )

    agent = SecurityAgent()

    findings = await analyze_agent_with_context(
        agent=agent,
        diff=state["diff"],
        relevant_code=state.get(
            "relevant_code",
            [],
        ),
        historical_context=state.get(
            "historical_context",
            "",
        ),
    )

    print(
        f"[LangGraph] Security Agent found "
        f"{len(findings)} finding(s)"
    )

    return {
        "security_findings": findings,
    }


# ============================================================
# PERFORMANCE AGENT
# ============================================================

async def run_performance_agent(
    state: ReviewState,
) -> ReviewState:
    print(
        "\n[LangGraph] ⚡ Performance Agent working..."
    )

    agent = PerformanceAgent()

    findings = await analyze_agent_with_context(
        agent=agent,
        diff=state["diff"],
        relevant_code=state.get(
            "relevant_code",
            [],
        ),
        historical_context=state.get(
            "historical_context",
            "",
        ),
    )

    print(
        f"[LangGraph] Performance Agent found "
        f"{len(findings)} finding(s)"
    )

    return {
        "performance_findings": findings,
    }


# ============================================================
# STYLE AGENT
# ============================================================

async def run_style_agent(
    state: ReviewState,
) -> ReviewState:
    print(
        "\n[LangGraph] 🎨 Style Agent working..."
    )

    agent = StyleAgent()

    findings = await analyze_agent_with_context(
        agent=agent,
        diff=state["diff"],
        relevant_code=state.get(
            "relevant_code",
            [],
        ),
        historical_context=state.get(
            "historical_context",
            "",
        ),
    )

    print(
        f"[LangGraph] Style Agent found "
        f"{len(findings)} finding(s)"
    )

    return {
        "style_findings": findings,
    }


# ============================================================
# TEST AGENT
# ============================================================

async def run_test_agent(
    state: ReviewState,
) -> ReviewState:
    print(
        "\n[LangGraph] 🧪 Test Agent working..."
    )

    agent = TestAgent()

    findings = await analyze_agent_with_context(
        agent=agent,
        diff=state["diff"],
        relevant_code=state.get(
            "relevant_code",
            [],
        ),
        historical_context=state.get(
            "historical_context",
            "",
        ),
    )

    print(
        f"[LangGraph] Test Agent found "
        f"{len(findings)} finding(s)"
    )

    return {
        "test_findings": findings,
    }


# ============================================================
# AGGREGATE FINDINGS
# ============================================================

def aggregate_findings(
    state: ReviewState,
) -> ReviewState:
    print(
        "\n[LangGraph] 🔗 Aggregating findings..."
    )

    bug_findings = state.get(
        "bug_findings",
        [],
    )

    security_findings = state.get(
        "security_findings",
        [],
    )

    performance_findings = state.get(
        "performance_findings",
        [],
    )

    style_findings = state.get(
        "style_findings",
        [],
    )

    test_findings = state.get(
        "test_findings",
        [],
    )

    all_findings = (
        bug_findings
        + security_findings
        + performance_findings
        + style_findings
        + test_findings
    )

    # --------------------------------------------------------
    # Deduplicate findings
    # Same file + line + title = likely duplicate.
    # --------------------------------------------------------

    unique_findings: list[ReviewFinding] = []

    seen: set[
        tuple[str, int | None, str]
    ] = set()

    for finding in all_findings:

        key = (
            finding.file,
            finding.line,
            finding.title.strip().lower(),
        )

        if key in seen:
            continue

        seen.add(key)
        unique_findings.append(finding)

    print(
        f"[LangGraph] Total findings: "
        f"{len(all_findings)}"
    )

    print(
        f"[LangGraph] Unique findings: "
        f"{len(unique_findings)}"
    )

    return {
        "all_findings": unique_findings,
    }


# ============================================================
# VERIFIER
# ============================================================

async def run_verifier(
    state: ReviewState,
) -> ReviewState:
    print(
        "\n[LangGraph] 🔍 Verifier working..."
    )

    verifier = VerifierAgent()

    verified_findings = await verify_findings_with_context(
        verifier=verifier,
        diff=state["diff"],
        findings=state.get(
            "all_findings",
            [],
        ),
        relevant_code=state.get(
            "relevant_code",
            [],
        ),
        validation_output=state.get("validation_output", ""),
        historical_context=state.get(
            "historical_context",
            "",
        ),
    )

    print(
        f"[LangGraph] Verifier kept "
        f"{len(verified_findings)} finding(s)"
    )

    return {
        "verified_findings": verified_findings,
    }


# ============================================================
# RISK SCORER
# ============================================================


def calculate_overall_risk(
    findings: list[ReviewFinding],
    validation_failed: bool = False,
    validation_output: str = "",
) -> str:
    severity_priority = {
        "info": 1,
        "low": 2,
        "medium": 3,
        "high": 4,
        "critical": 5,
    }

    priority_severity = {
        value: key
        for key, value in severity_priority.items()
    }

    # Baseline risk from verified findings.
    if not findings:
        base_risk = "info"
    else:
        base_risk = max(
            findings,
            key=lambda finding: severity_priority.get(
                finding.severity.lower(),
                1,
            ),
        ).severity.lower()

    base_score = severity_priority.get(base_risk, 1)

    # No validation failure means no adjustment.
    if not validation_failed:
        return base_risk

    # Only explicit pytest failure evidence can raise
    # the risk. Lint/type-check failures alone don't.
    output = validation_output.lower()

    test_failure_indicators = (
        "pytest failed",
        "tests failed",
        "failed test",
        "test session",
        "assertionerror",
    )

    has_test_failure = any(
        indicator in output
        for indicator in test_failure_indicators
    )

    if not has_test_failure:
        return base_risk

    # Raise risk by one level, capped at critical.
    adjusted_score = min(base_score + 1, 5)

    return priority_severity[adjusted_score]



def run_risk_scorer(
    state: ReviewState,
) -> ReviewState:
    print(
        "\n[LangGraph] 🎯 Risk Scorer working..."
    )

    findings = state.get(
        "verified_findings",
        [],
    )

    validation = state.get(
        "validation",
        {},
    )

    validation_failed = (
        not validation.get(
            "validation_passed",
            True,
        )
    )

    validation_output = state.get(
        "validation_output",
        "",
    )

    overall_risk = calculate_overall_risk(
        findings=findings,
        validation_failed=validation_failed,
        validation_output=validation_output,
    )

    print(
        f"[LangGraph] Validation failed: "
        f"{validation_failed}"
    )

    print(
        f"[LangGraph] Overall risk: "
        f"{overall_risk}"
    )

    return {
        "overall_risk": overall_risk,
        "final_findings": findings,
    }

# ============================================================
# FINAL REVIEW
# ============================================================

async def run_final_review(
    state: ReviewState,
) -> ReviewState:
    print(
        "\n[LangGraph] 📝 Final Review working..."
    )

    agent = FinalReviewAgent()

    findings = state.get(
        "verified_findings",
        [],
    )

    overall_risk = state.get(
        "overall_risk",
        "info",
    )

    summary = await agent.generate_summary(
        findings=findings,
        overall_risk=overall_risk,
    )

    print(
        "[LangGraph] Final review generated."
    )

    return {
        "summary": summary,
    }


# ============================================================
# BUILD GRAPH
# ============================================================

def build_review_graph():
    builder = StateGraph(ReviewState)

    # ========================================================
    # NODES
    # ========================================================

    builder.add_node(
        "load_pull_request",
        load_pull_request,
    )

    builder.add_node(
        "checkout_repository",
        checkout_repository,
    )

    builder.add_node(
        "analyze_context",
        analyze_context,
    )

    # Phase 3.14
    builder.add_node(
        "index_repository",
        index_repository,
    )

    # Phase 3.13
    builder.add_node(
        "retrieve_relevant_code",
        retrieve_relevant_code,
    )

    # Phase 3.15
    builder.add_node(
        "retrieve_historical_context",
        retrieve_historical_context,
    )

    builder.add_node(
        "bug_agent",
        run_bug_agent,
    )

    builder.add_node(
        "security_agent",
        run_security_agent,
    )

    builder.add_node(
        "performance_agent",
        run_performance_agent,
    )

    builder.add_node(
        "style_agent",
        run_style_agent,
    )

    builder.add_node(
        "test_agent",
        run_test_agent,
    )

    builder.add_node(
        "aggregate_findings",
        aggregate_findings,
    )

    builder.add_node(
        "run_validation",
        run_validation,
    )

    builder.add_node(
        "verifier",
        run_verifier,
    )

    builder.add_node(
        "risk_scorer",
        run_risk_scorer,
    )

    builder.add_node(
        "final_review",
        run_final_review,
    )

    # ========================================================
    # START → LOAD PR
    # ========================================================

    builder.add_edge(
        START,
        "load_pull_request",
    )

    # ========================================================
    # LOAD PR → ANALYZE
    # ========================================================

    builder.add_edge(
        "load_pull_request",
        "checkout_repository",
    )

    builder.add_edge(
        "checkout_repository",
        "analyze_context",
    )

    # ========================================================
    # ANALYZE → INDEX REPOSITORY
    # ========================================================

    builder.add_edge(
        "analyze_context",
        "index_repository",
    )

    # ========================================================
    # INDEX → RAG + HISTORY
    # ========================================================

    builder.add_edge(
        "index_repository",
        "retrieve_relevant_code",
    )

    builder.add_edge(
        "index_repository",
        "retrieve_historical_context",
    )

    # ========================================================
    # RAG + HISTORY → PARALLEL AGENTS
    # ========================================================

    # Relevant code → agents

    builder.add_edge(
        "retrieve_relevant_code",
        "bug_agent",
    )

    builder.add_edge(
        "retrieve_relevant_code",
        "security_agent",
    )

    builder.add_edge(
        "retrieve_relevant_code",
        "performance_agent",
    )

    builder.add_edge(
        "retrieve_relevant_code",
        "style_agent",
    )

    builder.add_edge(
        "retrieve_relevant_code",
        "test_agent",
    )

    # Historical context → agents

    builder.add_edge(
        "retrieve_historical_context",
        "bug_agent",
    )

    builder.add_edge(
        "retrieve_historical_context",
        "security_agent",
    )

    builder.add_edge(
        "retrieve_historical_context",
        "performance_agent",
    )

    builder.add_edge(
        "retrieve_historical_context",
        "style_agent",
    )

    builder.add_edge(
        "retrieve_historical_context",
        "test_agent",
    )

    # ========================================================
    # AGENTS → AGGREGATOR
    # ========================================================

    builder.add_edge(
        "bug_agent",
        "aggregate_findings",
    )

    builder.add_edge(
        "security_agent",
        "aggregate_findings",
    )

    builder.add_edge(
        "performance_agent",
        "aggregate_findings",
    )

    builder.add_edge(
        "style_agent",
        "aggregate_findings",
    )

    builder.add_edge(
        "test_agent",
        "aggregate_findings",
    )

    # ========================================================
    # AGGREGATOR → VERIFIER
    # ========================================================

    builder.add_edge(
        "aggregate_findings",
        "run_validation",
    )

    builder.add_edge(
        "run_validation",
        "verifier",
    )

    # ========================================================
    # VERIFIER → RISK SCORER
    # ========================================================

    builder.add_edge(
        "verifier",
        "risk_scorer",
    )

    # ========================================================
    # RISK SCORER → FINAL REVIEW
    # ========================================================

    builder.add_edge(
        "risk_scorer",
        "final_review",
    )

    # ========================================================
    # FINAL REVIEW → END
    # ========================================================

    builder.add_edge(
        "final_review",
        END,
    )


    return builder.compile()





review_graph = build_review_graph()
