from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass


@dataclass
class TestRunResult:
    command: list[str]
    exit_code: int
    passed: bool
    timed_out: bool
    stdout: str
    stderr: str

    @property
    def output(self) -> str:
        parts: list[str] = []

        if self.stdout.strip():
            parts.append(self.stdout.strip())

        if self.stderr.strip():
            parts.append(self.stderr.strip())

        return "\n".join(parts)


class TestRunner:
    DEFAULT_TIMEOUT = 300

    async def run(
        self,
        command: list[str],
        cwd: str,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> TestRunResult:
        if not command:
            raise ValueError("Test command cannot be empty.")

        if timeout <= 0:
            raise ValueError("Timeout must be greater than zero.")

        process = await asyncio.create_subprocess_exec(
            *command,
            cwd=cwd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout,
            )

            exit_code = (
                process.returncode
                if process.returncode is not None
                else -1
            )

            return TestRunResult(
                command=command,
                exit_code=exit_code,
                passed=exit_code == 0,
                timed_out=False,
                stdout=stdout.decode("utf-8", errors="replace"),
                stderr=stderr.decode("utf-8", errors="replace"),
            )

        except asyncio.TimeoutError:
            process.kill()

            stdout, stderr = await process.communicate()

            return TestRunResult(
                command=command,
                exit_code=-1,
                passed=False,
                timed_out=True,
                stdout=stdout.decode("utf-8", errors="replace"),
                stderr=stderr.decode("utf-8", errors="replace"),
            )

    async def run_pytest(
        self,
        cwd: str,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> TestRunResult:
        return await self.run(
            command=[sys.executable, "-m", "pytest"],
            cwd=cwd,
            timeout=timeout,
        )