from dataclasses import dataclass

from app.github.client import GitHubClient


@dataclass
class RepositoryFile:
    path: str
    sha: str
    size: int | None
    url: str | None


class RepositoryFetcher:
    def __init__(self) -> None:
        self.github = GitHubClient()

    async def get_files(
        self,
        owner: str,
        repo: str,
        branch: str = "main",
    ) -> list[RepositoryFile]:

        tree = await self.github.get_repository_tree(
            owner=owner,
            repo=repo,
            branch=branch,
        )

        files: list[RepositoryFile] = []

        for item in tree:
            if item.get("type") != "blob":
                continue

            files.append(
                RepositoryFile(
                    path=item["path"],
                    sha=item.get("sha", ""),
                    size=item.get("size"),
                    url=item.get("url"),
                )
            )

        return files