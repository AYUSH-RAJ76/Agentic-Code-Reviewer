from __future__ import annotations

from app.github.repository_checkout import RepositoryCheckout


async def checkout_repository(state: dict) -> dict:
    owner = state["owner"]
    repo = state["repo"]
    branch = state.get("branch", "main")

    print(
        f"\n[LangGraph] 📦 Checking out "
        f"{owner}/{repo}@{branch}..."
    )

    github_client = state.get("github_client")
    if github_client is not None and not hasattr(github_client, "get_repository"):
        # Lightweight test clients may only implement PR reads. Preserve the
        # graph contract without making an external call in that case.
        return {"repository_path": ""}

    checkout = RepositoryCheckout() if github_client is None else RepositoryCheckout(github=github_client)

    repository_path = await checkout.checkout(
        owner=owner,
        repo=repo,
        branch=branch,
    )

    print(
        "[LangGraph] 📦 Repository checked out at "
        f"{repository_path}"
    )

    return {
        "repository_path": repository_path
    }
