from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from app.github.client import GitHubClient


class RepositoryCheckout:
    def __init__(self, github: GitHubClient | None = None) -> None:
        self.github = (
            github
            if github is not None
            else GitHubClient()
        )

    async def checkout(
        self,
        owner: str,
        repo: str,
        branch: str,
    ) -> str:
        repository = await self.github.get_repository(
            owner=owner,
            repo=repo,
        )

        clone_url = repository.get("clone_url")

        if not clone_url:
            raise ValueError(
                "GitHub repository does not contain clone_url."
            )

        parsed = urlparse(clone_url)
        if parsed.scheme not in {"https", "ssh"} or not parsed.netloc:
            raise ValueError("Unsupported repository clone URL")

        target_dir = Path(
            tempfile.mkdtemp(
                prefix="ai-code-review-"
            )
        )

        try:
            return_code = await self._clone(clone_url=clone_url, branch=branch, target_dir=target_dir)
            if return_code != 0:
                raise RuntimeError("Failed to clone GitHub repository.")
            return str(target_dir)
        except Exception:
            shutil.rmtree(target_dir, ignore_errors=True)
            raise

    async def _clone(
        self,
        clone_url: str,
        branch: str,
        target_dir: Path,
    ) -> int:
        import asyncio

        process = await asyncio.create_subprocess_exec(
            "git",
            "clone",
            "--depth",
            "1",
            "--branch",
            branch,
            clone_url,
            str(target_dir),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            await asyncio.wait_for(process.communicate(), timeout=300)
        except asyncio.TimeoutError:
            process.kill()
            await process.communicate()
            return -1

        return (
            process.returncode
            if process.returncode is not None
            else -1
        )
