import re
import subprocess
import sys
import time
from pathlib import Path, PurePosixPath
from typing import ClassVar

from src.schemas import RunTestsRequest, RunTestsResult, ToolExecutionError

_SAFE_TARGET_RE = re.compile(r"^[A-Za-z0-9_./:-]+$")


def _truncate_head_tail(text: str, max_chars: int) -> tuple[str, bool]:
    if len(text) <= max_chars:
        return text, False
    marker = "\n...[truncated]...\n"
    budget = max_chars - len(marker)
    if budget <= 0:
        return text[:max_chars], True
    head = budget // 2
    tail = budget - head
    return f"{text[:head]}{marker}{text[-tail:]}", True


class PytestRunner:
    """Allowlisted pytest TestRunner executing with shell=False inside workspace_root."""

    __test__: ClassVar[bool] = False

    def __init__(
        self,
        workspace_root: Path,
        *,
        timeout_seconds: float = 30.0,
        max_output_chars: int = 8000,
    ) -> None:
        self.workspace_root = workspace_root.resolve()
        self.timeout_seconds = timeout_seconds
        self.max_output_chars = max_output_chars

    def run_tests(self, request: RunTestsRequest) -> RunTestsResult:
        cmd: list[str] = [sys.executable, "-m", "pytest", "-q"]
        if request.target is not None:
            target = request.target.strip()
            if (
                not target
                or target.startswith("/")
                or target.startswith("-")
                or ".." in PurePosixPath(target).parts
                or not _SAFE_TARGET_RE.match(target)
            ):
                raise ToolExecutionError(
                    "disallowed_command", f"unsafe test target: {request.target}"
                )
            cmd.append(target)

        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                cwd=self.workspace_root,
                capture_output=True,
                text=True,
                shell=False,
                timeout=self.timeout_seconds,
            )
        except subprocess.TimeoutExpired as exc:
            raise ToolExecutionError(
                "timeout", f"pytest timed out after {self.timeout_seconds}s"
            ) from exc
        except OSError as exc:
            raise ToolExecutionError("execution_error", f"failed to launch pytest: {exc}") from exc

        duration = time.perf_counter() - t0
        combined = "\n".join(part for part in (proc.stdout, proc.stderr) if part)
        output, truncated = _truncate_head_tail(combined, self.max_output_chars)
        return RunTestsResult(
            exit_code=proc.returncode,
            passed=proc.returncode == 0,
            output=output,
            truncated=truncated,
            duration_seconds=duration,
        )
