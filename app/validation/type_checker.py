
from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class TypeCheckResult:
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


class MypyTypeChecker:
    DEFAULT_TIMEOUT = 120

    async def run(
        self,
        cwd: str,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> TypeCheckResult:
        if timeout <= 0:
            raise ValueError(
                "Timeout must be greater than zero."
            )

        command = [
            sys.executable,
            "-m",
            "mypy",
            ".",
        ]

        # Handle directories without Python files.
        # Mypy exits with code 2 when no files are found.
        python_files = list(
            Path(cwd).rglob("*.py")
        )

        if not python_files:
            return TypeCheckResult(
                command=command,
                exit_code=0,
                passed=True,
                timed_out=False,
                stdout=(
                    "No Python files found. "
                    "Type checking skipped."
                ),
                stderr="",
            )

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

            return TypeCheckResult(
                command=command,
                exit_code=exit_code,
                passed=exit_code == 0,
                timed_out=False,
                stdout=stdout.decode(
                    "utf-8",
                    errors="replace",
                ),
                stderr=stderr.decode(
                    "utf-8",
                    errors="replace",
                ),
            )

        except asyncio.TimeoutError:
            process.kill()

            stdout, stderr = await process.communicate()

            return TypeCheckResult(
                command=command,
                exit_code=-1,
                passed=False,
                timed_out=True,
                stdout=stdout.decode(
                    "utf-8",
                    errors="replace",
                ),
                stderr=stderr.decode(
                    "utf-8",
                    errors="replace",
                ),
            )