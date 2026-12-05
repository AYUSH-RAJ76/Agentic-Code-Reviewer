from app.rag.history import RepositoryHistoryRetriever
from app.rag.indexer import RepositoryIndexer
from app.rag.smart_retriever import SmartRepositoryRetriever


async def index_repository(state: dict) -> dict:
    """
    Incrementally index the repository.

    Only files whose SHA has changed are re-indexed.
    """

    owner = state["owner"]
    repo = state["repo"]

    branch = state.get("branch", "main")

    github_client = state.get("github_client")
    if github_client is not None and not hasattr(github_client, "get_repository_tree"):
        return {"indexed_file_count": 0}

    print(
        f"\n[LangGraph] 📚 Incremental repository indexing "
        f"for {owner}/{repo}@{branch}..."
    )

    indexer = RepositoryIndexer()

    indexed_count = await indexer.index_repository(
        owner=owner,
        repo=repo,
        branch=branch,
    )

    print(
        f"[LangGraph] 📚 Indexed/re-indexed "
        f"{indexed_count} file(s)"
    )

    return {}


def retrieve_relevant_code(state: dict) -> dict:
    """
    Retrieve repository code relevant to the current PR.

    Smart retrieval prioritizes files directly changed by
    the PR while still using semantic similarity.
    """

    diff = state.get("diff", "")

    if not diff.strip():
        return {
            "relevant_code": []
        }

    changed_files = state.get(
        "changed_files",
        [],
    )

    github_client = state.get("github_client")
    if github_client is not None and not hasattr(github_client, "get_repository_tree"):
        return {"relevant_code": []}

    print(
        f"\n[LangGraph] 🔎 Retrieving relevant repository code..."
    )

    retriever = SmartRepositoryRetriever()

    documents = retriever.retrieve(
        diff=diff,
        changed_files=changed_files,
        k=5,
    )

    relevant_code = []

    for document in documents:
        relevant_code.append(
            {
                "file_path": document.metadata.get(
                    "file_path",
                    "unknown",
                ),
                "chunk_index": document.metadata.get(
                    "chunk_index",
                    0,
                ),
                "content": document.page_content,
            }
        )

    print(
        f"[LangGraph] 🔎 Retrieved "
        f"{len(relevant_code)} relevant code chunk(s)"
    )

    return {
        "relevant_code": relevant_code
    }


async def retrieve_historical_context(
    state: dict,
) -> dict:
    """
    Retrieve recent commit history for files changed
    by the current pull request.
    """

    owner = state["owner"]
    repo = state["repo"]

    branch = state.get(
        "branch",
        "main",
    )

    changed_files = state.get(
        "changed_files",
        [],
    )

    github_client = state.get("github_client")
    if github_client is not None and not hasattr(github_client, "get_file_commits"):
        return {"historical_context": []}

    if not changed_files:
        return {
            "historical_context": []
        }

    print(
        "\n[LangGraph] 🕐 Retrieving historical repository context..."
    )

    retriever = RepositoryHistoryRetriever()

    history = await retriever.retrieve(
        owner=owner,
        repo=repo,
        file_paths=changed_files,
        branch=branch,
        limit_per_file=3,
    )

    print(
        f"[LangGraph] 🕐 Retrieved "
        f"{len(history)} historical commit(s)"
    )

    return {
        "historical_context": history
    }
