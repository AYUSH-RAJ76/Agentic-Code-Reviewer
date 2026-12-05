import httpx

from app.core.config import get_settings


class GitHubReviewStatusPublisher:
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

    async def publish_status(
        self,
        owner: str,
        repo: str,
        sha: str,
        state: str,
        description: str,
        target_url: str | None = None,
    ) -> dict:
        """Publish a GitHub commit status."""

        allowed_states = {
            "pending",
            "success",
            "failure",
            "error",
        }

        if state not in allowed_states:
            raise ValueError(
                f"Invalid GitHub status: {state}"
            )

        payload = {
            "state": state,
            "context": "AI Code Review",
            "description": description[:140],
        }

        if target_url:
            payload["target_url"] = target_url

        url = (
            f"{self.BASE_URL}/repos/{owner}/{repo}"
            f"/statuses/{sha}"
        )

        async with httpx.AsyncClient(
            headers=self.headers,
            timeout=30.0,
        ) as client:
            response = await client.post(
                url,
                json=payload,
            )

            response.raise_for_status()

            return response.json()