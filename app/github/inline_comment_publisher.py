import logging

import httpx

from app.core.config import get_settings
from app.core.retry import retry_async


logger = logging.getLogger(__name__)


class GitHubInlineCommentPublisher:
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

    @staticmethod
    @retry_async(
        max_attempts=3,
        base_delay=1.0,
        max_delay=10.0,
    )
    async def _get_pull_request_files_page(
        client: httpx.AsyncClient,
        url: str,
    ) -> httpx.Response:
        """
        Fetch one page of PR files with retry support.

        This is a GET request, so retrying transient failures
        is safe.
        """

        response = await client.get(
            url,
            params={"per_page": 100},
        )

        response.raise_for_status()

        return response

    async def get_pull_request_files(
        self,
        owner: str,
        repo: str,
        pull_number: int,
    ) -> list[dict]:
        """
        Fetch changed files and their diffs from GitHub.

        Phase 5.8.2:
        GET requests are retried for transient failures.
        """

        url = (
            f"{self.BASE_URL}/repos/{owner}/{repo}"
            f"/pulls/{pull_number}/files"
        )

        files = []

        async with httpx.AsyncClient(
            headers=self.headers,
            timeout=30.0,
        ) as client:
            while url:
                response = await self._get_pull_request_files_page(
                    client,
                    url,
                )

                batch = response.json()

                if not isinstance(batch, list):
                    raise ValueError(
                        "Invalid PR files response from GitHub"
                    )

                files.extend(batch)

                # Follow pagination if GitHub returns a next page.
                next_url = None
                link_header = response.headers.get("Link", "")

                for link in link_header.split(","):
                    if 'rel="next"' in link:
                        next_url = link[
                            link.find("<") + 1 : link.find(">")
                        ]
                        break

                url = next_url

        return files

    @staticmethod
    def parse_added_lines(patch: str) -> set[int]:
        """
        Return new-file line numbers added or context lines
        in the PR diff. Deleted lines are not commentable.
        """

        valid_lines = set()
        new_line = 0

        for line in patch.splitlines():
            if line.startswith("@@"):
                # Example: @@ -10,2 +10,4 @@
                try:
                    new_part = (
                        line.split(" +", 1)[1]
                        .split(" ", 1)[0]
                    )
                    new_line = int(
                        new_part.split(",", 1)[0]
                    )
                except (IndexError, ValueError):
                    continue

            elif line.startswith("+++"):
                continue

            elif line.startswith("---"):
                continue

            elif line.startswith("+"):
                valid_lines.add(new_line)
                new_line += 1

            elif line.startswith("-"):
                # Deleted lines don't advance the new-file line number.
                continue

            else:
                # Context line
                valid_lines.add(new_line)
                new_line += 1

        return valid_lines

    @staticmethod
    def format_inline_comment(finding: dict) -> str:
        severity = str(
            finding.get("severity", "unknown")
        ).upper()

        title = str(
            finding.get("title", "Untitled finding")
        )

        description = str(
            finding.get("description", "")
        )

        suggestion = str(
            finding.get("suggestion", "")
        )

        body = [
            f"**[{severity}] {title}**",
            "",
            description,
        ]

        if suggestion:
            body.extend(
                [
                    "",
                    f"**Suggestion:** {suggestion}",
                ]
            )

        body.extend(
            [
                "",
                "_AI-generated review finding._",
            ]
        )

        return "\n".join(body)

    async def post_inline_comments(
        self,
        owner: str,
        repo: str,
        pull_number: int,
        commit_id: str,
        findings: list[dict],
    ) -> dict:
        """
        Post inline comments only where the finding line
        is present in the PR diff.
        """

        files = await self.get_pull_request_files(
            owner,
            repo,
            pull_number,
        )

        valid_locations = {}

        for file_data in files:
            filename = file_data.get("filename")
            patch = file_data.get("patch")

            if not filename or not patch:
                continue

            valid_locations[filename] = (
                self.parse_added_lines(patch)
            )

        posted = 0
        skipped = 0
        errors = []

        async with httpx.AsyncClient(
            headers=self.headers,
            timeout=30.0,
        ) as client:
            for finding in findings:
                if hasattr(finding, "model_dump"):
                    finding = finding.model_dump()

                if not isinstance(finding, dict):
                    skipped += 1
                    continue

                file_path = finding.get("file")
                line = finding.get("line")

                if (
                    not isinstance(file_path, str)
                    or not isinstance(line, int)
                    or isinstance(line, bool)
                    or line <= 0
                    or line
                    not in valid_locations.get(
                        file_path,
                        set(),
                    )
                ):
                    skipped += 1
                    continue

                body = self.format_inline_comment(
                    finding
                )

                payload = {
                    "body": body,
                    "commit_id": commit_id,
                    "path": file_path,
                    "line": line,
                    "side": "RIGHT",
                }

                url = (
                    f"{self.BASE_URL}/repos/{owner}/{repo}"
                    f"/pulls/{pull_number}/comments"
                )

                try:
                    # Intentionally NOT wrapped in retry_async.
                    #
                    # GitHub may accept the POST while the client
                    # experiences a timeout. Retrying blindly could
                    # create duplicate inline comments.
                    response = await client.post(
                        url,
                        json=payload,
                    )

                    response.raise_for_status()
                    posted += 1

                except httpx.HTTPStatusError as exc:
                    errors.append(
                        f"{file_path}:{line} -> HTTP "
                        f"{exc.response.status_code}"
                    )

        return {
            "posted": posted,
            "skipped": skipped,
            "errors": errors,
        }