from app.agents.reviewer import PRReviewer
from app.github.client import GitHubClient
from app.models.review import ReviewResult


class ReviewService:
    def __init__(
        self,
        github_client: GitHubClient | None = None,
        reviewer: PRReviewer | None = None,
    ) -> None:
        self.github_client = github_client or GitHubClient()
        self.reviewer = reviewer or PRReviewer()

    async def review_pull_request(
        self,
        owner: str,
        repo: str,
        pull_number: int,
    ) -> ReviewResult:
        # Fetch the real PR diff from GitHub
        diff = await self.github_client.get_pull_request_diff(
            owner=owner,
            repo=repo,
            pull_number=pull_number,
        )

        if not diff.strip():
            raise ValueError("Pull request contains an empty diff")

        # Send the real diff to the AI reviewer
        result = await self.reviewer.review_diff(diff)

        return result