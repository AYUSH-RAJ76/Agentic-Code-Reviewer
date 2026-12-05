import pytest

from app.core.config import get_settings
from app.github.client import GitHubClient


@pytest.mark.asyncio
async def test_github_authentication():
    github = GitHubClient()

    user = await github.get_authenticated_user()

    assert user["login"]
    assert user["id"]


@pytest.mark.asyncio
async def test_get_repository():
    settings = get_settings()

    assert settings.github_test_owner
    assert settings.github_test_repo

    github = GitHubClient()

    repository = await github.get_repository(
        owner=settings.github_test_owner,
        repo=settings.github_test_repo,
    )

    assert repository["name"] == settings.github_test_repo
    assert repository["owner"]["login"].lower() == (
        settings.github_test_owner.lower()
    )


@pytest.mark.asyncio
async def test_get_pull_request():
    settings = get_settings()

    assert settings.github_test_owner
    assert settings.github_test_repo
    assert settings.github_test_pr_number

    github = GitHubClient()

    pr = await github.get_pull_request(
        owner=settings.github_test_owner,
        repo=settings.github_test_repo,
        pull_number=settings.github_test_pr_number,
    )

    assert pr["number"] == settings.github_test_pr_number
    assert pr["title"]


@pytest.mark.asyncio
async def test_get_changed_files():
    settings = get_settings()

    github = GitHubClient()

    files = await github.get_changed_files(
        owner=settings.github_test_owner,
        repo=settings.github_test_repo,
        pull_number=settings.github_test_pr_number,
    )

    assert isinstance(files, list)
    assert len(files) > 0

    first_file = files[0]

    assert "filename" in first_file
    assert "status" in first_file
    assert "changes" in first_file


@pytest.mark.asyncio
async def test_get_pull_request_diff():
    settings = get_settings()

    github = GitHubClient()

    diff = await github.get_pull_request_diff(
        owner=settings.github_test_owner,
        repo=settings.github_test_repo,
        pull_number=settings.github_test_pr_number,
    )

    assert isinstance(diff, str)
    assert len(diff) > 0
    assert "diff --git" in diff


@pytest.mark.asyncio
async def test_get_repository_tree():
    settings = get_settings()

    github = GitHubClient()

    tree = await github.get_repository_tree(
        owner=settings.github_test_owner,
        repo=settings.github_test_repo,
        branch="main",
    )

    assert isinstance(tree, list)
    assert len(tree) > 0

    assert any(
        item.get("type") == "blob"
        for item in tree
    )
@pytest.mark.asyncio
async def test_get_repository_file():
    settings = get_settings()

    github = GitHubClient()

    # Get the ACTUAL files from the repository
    tree = await github.get_repository_tree(
        owner=settings.github_test_owner,
        repo=settings.github_test_repo,
        branch="main",
    )

    # Select an actual file returned by GitHub
    files = [
        item
        for item in tree
        if item.get("type") == "blob"
    ]

    assert len(files) > 0

    file_path = files[0]["path"]

    # Fetch that ACTUAL file
    content = await github.get_repository_file(
        owner=settings.github_test_owner,
        repo=settings.github_test_repo,
        path=file_path,
        branch="main",
    )

    assert isinstance(content, str)
    assert len(content) > 0