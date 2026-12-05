import base64

import httpx

from app.core.config import get_settings


class GitHubClient:
    BASE_URL = "https://api.github.com"

    def __init__(self) -> None:
        settings = get_settings()

        if not settings.github_token:
            raise ValueError("GITHUB_TOKEN is not configured")

        self.headers = {
            "Authorization": f"Bearer {settings.github_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    async def get_authenticated_user(self) -> dict:
        async with httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers=self.headers,
            timeout=30.0,
        ) as client:

            response = await client.get("/user")

            response.raise_for_status()

            return response.json()

    async def get_repository(
        self,
        owner: str,
        repo: str,
    ) -> dict:

        async with httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers=self.headers,
            timeout=30.0,
        ) as client:

            response = await client.get(
                f"/repos/{owner}/{repo}"
            )

            response.raise_for_status()

            return response.json()

    async def get_pull_request(
        self,
        owner: str,
        repo: str,
        pull_number: int,
    ) -> dict:

        async with httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers=self.headers,
            timeout=30.0,
        ) as client:

            response = await client.get(
                f"/repos/{owner}/{repo}/pulls/{pull_number}"
            )

            response.raise_for_status()

            return response.json()

    async def get_changed_files(
        self,
        owner: str,
        repo: str,
        pull_number: int,
    ) -> list[dict]:

        async with httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers=self.headers,
            timeout=30.0,
        ) as client:

            response = await client.get(
                f"/repos/{owner}/{repo}/pulls/{pull_number}/files",
                params={"per_page": 100},
            )

            response.raise_for_status()

            return response.json()

    async def get_pull_request_diff(
        self,
        owner: str,
        repo: str,
        pull_number: int,
    ) -> str:

        headers = {
            **self.headers,
            "Accept": "application/vnd.github.diff",
        }

        async with httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers=headers,
            timeout=30.0,
        ) as client:

            response = await client.get(
                f"/repos/{owner}/{repo}/pulls/{pull_number}"
            )

            response.raise_for_status()

            return response.text

    async def get_repository_tree(
        self,
        owner: str,
        repo: str,
        branch: str = "main",
    ) -> list[dict]:

        async with httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers=self.headers,
            timeout=30.0,
        ) as client:

            response = await client.get(
                f"/repos/{owner}/{repo}/git/trees/{branch}",
                params={"recursive": "1"},
            )

            response.raise_for_status()

            data = response.json()

            if data.get("truncated"):
                raise RuntimeError(
                    "GitHub repository tree was truncated."
                )

            return data.get("tree", [])

    async def get_repository_file(
        self,
        owner: str,
        repo: str,
        path: str,
        branch: str = "main",
    ) -> str:

        async with httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers=self.headers,
            timeout=30.0,
        ) as client:

            response = await client.get(
                f"/repos/{owner}/{repo}/contents/{path}",
                params={"ref": branch},
            )

            response.raise_for_status()

            data = response.json()

            if data.get("type") != "file":
                raise ValueError(
                    f"Repository path is not a file: {path}"
                )

            content = data.get("content")

            if not content:
                raise ValueError(
                    f"No content returned for file: {path}"
                )

            return base64.b64decode(content).decode(
                "utf-8"
            )

    async def get_file_commits(
        self,
        owner: str,
        repo: str,
        path: str,
        branch: str = "main",
        limit: int = 5,
    ) -> list[dict]:
        """
        Get recent commits that modified a specific file.
        """

        if limit <= 0:
            return []

        async with httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers=self.headers,
            timeout=30.0,
        ) as client:

            response = await client.get(
                f"/repos/{owner}/{repo}/commits",
                params={
                    "path": path,
                    "sha": branch,
                    "per_page": min(limit, 100),
                },
            )

            response.raise_for_status()

            return response.json()