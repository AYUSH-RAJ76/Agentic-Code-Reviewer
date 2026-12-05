from app.github.client import GitHubClient


class RepositoryHistoryRetriever:
    """
    Retrieves recent commit history for files relevant
    to the current pull request.
    """

    def __init__(
        self,
        github: GitHubClient | None = None,
    ) -> None:
        self.github = (
            github
            if github is not None
            else GitHubClient()
        )

    async def retrieve(
        self,
        owner: str,
        repo: str,
        file_paths: list[str],
        branch: str = "main",
        limit_per_file: int = 3,
    ) -> list[dict]:

        history: list[dict] = []

        for file_path in file_paths:
            try:
                commits = await self.github.get_file_commits(
                    owner=owner,
                    repo=repo,
                    path=file_path,
                    branch=branch,
                    limit=limit_per_file,
                )
            except Exception:
                continue

            for commit in commits:
                commit_data = commit.get(
                    "commit",
                    {}
                )

                author = commit_data.get(
                    "author",
                    {}
                )

                history.append(
                    {
                        "file_path": file_path,
                        "sha": commit.get(
                            "sha",
                            "",
                        ),
                        "message": commit_data.get(
                            "message",
                            "",
                        ),
                        "author": author.get(
                            "name",
                            "unknown",
                        ),
                        "date": author.get(
                            "date",
                            "",
                        ),
                    }
                )

        return history