import ast
import posixpath
import re
from collections.abc import Callable, Sequence
from pathlib import PurePosixPath
from typing import ClassVar

from src.schemas import (
    EditFileRequest,
    EditFileResult,
    ListFilesRequest,
    ListFilesResult,
    ModelRequest,
    ModelResponse,
    ReadFileRequest,
    ReadFileResult,
    RunTestsRequest,
    RunTestsResult,
    ToolExecutionError,
    TraceEvent,
)


def _normalize_workspace_path(raw_path: str) -> str:
    stripped = raw_path.strip().replace("\\", "/")
    if not stripped:
        raise ToolExecutionError("path_outside_workspace", "path must not be empty")
    if stripped.startswith("/"):
        raise ToolExecutionError("path_outside_workspace", f"absolute path not allowed: {raw_path}")

    normalized = posixpath.normpath(stripped)
    parts = PurePosixPath(normalized).parts
    if any(part == ".." for part in parts):
        raise ToolExecutionError(
            "path_outside_workspace", f"path escapes workspace root: {raw_path}"
        )

    if normalized == ".":
        return "."

    if parts[0] == ".git" or (parts[0].startswith(".env") and parts[0] != ".env.example"):
        raise ToolExecutionError(
            "forbidden_path", f"access to protected path is forbidden: {raw_path}"
        )

    return normalized


class InMemoryWorkspace:
    """In-memory Workspace adapter enforcing the same jail and edit rules as LocalWorkspace."""

    def __init__(
        self,
        files: dict[str, str] | None = None,
        *,
        protect_tests_dir: bool = True,
    ) -> None:
        self._files: dict[str, str] = {}
        self.protect_tests_dir = protect_tests_dir
        if files:
            for path, content in files.items():
                clean = posixpath.normpath(path.strip().replace("\\", "/"))
                self._files[clean] = content

    def _is_hidden_entry(self, path: str) -> bool:
        first_part = PurePosixPath(path).parts[0]
        if first_part == ".git":
            return True
        return first_part.startswith(".env") and first_part != ".env.example"

    def list_files(self, request: ListFilesRequest) -> ListFilesResult:
        norm = _normalize_workspace_path(request.path)
        visible = [p for p in sorted(self._files) if not self._is_hidden_entry(p)]
        if norm == ".":
            return ListFilesResult(entries=tuple(visible))

        prefix = f"{norm}/"
        matched = [p for p in visible if p == norm or p.startswith(prefix)]
        if not matched:
            raise ToolExecutionError("file_not_found", f"path not found: {request.path}")
        return ListFilesResult(entries=tuple(matched))

    def read_file(self, request: ReadFileRequest) -> ReadFileResult:
        norm = _normalize_workspace_path(request.path)
        if norm not in self._files:
            raise ToolExecutionError("file_not_found", f"file not found: {request.path}")
        content = self._files[norm]
        return ReadFileResult(path=norm, content=content, line_count=len(content.splitlines()))

    def edit_file(self, request: EditFileRequest) -> EditFileResult:
        norm = _normalize_workspace_path(request.path)
        parts = PurePosixPath(norm).parts
        if self.protect_tests_dir and parts[0] == "tests":
            raise ToolExecutionError(
                "forbidden_path", f"editing tests directory is forbidden: {request.path}"
            )

        exists = norm in self._files
        if not exists:
            if request.old_str != "":
                raise ToolExecutionError("file_not_found", f"file not found: {request.path}")
            candidate = request.new_str
            created = True
            replacements = 0
        else:
            if request.old_str == "":
                raise ToolExecutionError(
                    "ambiguous_match",
                    f"file already exists; old_str cannot be empty: {request.path}",
                )
            existing = self._files[norm]
            count = existing.count(request.old_str)
            if count == 0:
                raise ToolExecutionError("no_match", f"old_str not found in {request.path}")
            if count > 1:
                raise ToolExecutionError(
                    "ambiguous_match",
                    f"old_str matched {count} times in {request.path}; must match exactly once",
                )
            candidate = existing.replace(request.old_str, request.new_str, 1)
            created = False
            replacements = 1

        if norm.endswith(".py"):
            try:
                ast.parse(candidate, filename=norm)
            except SyntaxError as exc:
                raise ToolExecutionError(
                    "syntax_error", f"invalid Python syntax in {norm}: {exc.msg}"
                ) from exc

        self._files[norm] = candidate
        return EditFileResult(path=norm, created=created, replacements=replacements)


class FakeModelClient:
    """Deterministic scripted ModelClient for unit and integration tests."""

    def __init__(
        self,
        responses: Sequence[ModelResponse] | None = None,
        *,
        handler: Callable[[ModelRequest], ModelResponse] | None = None,
    ) -> None:
        if (responses is None) == (handler is None):
            raise ValueError("Provide exactly one of responses or handler")
        self._responses: list[ModelResponse] = list(responses) if responses is not None else []
        self._handler = handler
        self.requests: list[ModelRequest] = []

    async def complete(self, request: ModelRequest) -> ModelResponse:
        self.requests.append(request)
        if self._handler is not None:
            return self._handler(request)
        if not self._responses:
            raise RuntimeError("FakeModelClient response queue exhausted")
        return self._responses.pop(0)


_SAFE_TARGET_RE = re.compile(r"^[A-Za-z0-9_./:-]+$")


class FakeTestRunner:
    """Deterministic scripted TestRunner enforcing target allowlist validation."""

    __test__: ClassVar[bool] = False

    def __init__(
        self,
        results: Sequence[RunTestsResult] | None = None,
        *,
        handler: Callable[[RunTestsRequest], RunTestsResult] | None = None,
    ) -> None:
        if (results is None) == (handler is None):
            raise ValueError("Provide exactly one of results or handler")
        self._results: list[RunTestsResult] = list(results) if results is not None else []
        self._handler = handler
        self.requests: list[RunTestsRequest] = []

    def run_tests(self, request: RunTestsRequest) -> RunTestsResult:
        if request.target is not None:
            target = request.target.strip()
            if (
                not target
                or target.startswith("/")
                or ".." in PurePosixPath(target).parts
                or not _SAFE_TARGET_RE.match(target)
            ):
                raise ToolExecutionError(
                    "disallowed_command", f"unsafe test target: {request.target}"
                )

        self.requests.append(request)
        if self._handler is not None:
            return self._handler(request)
        if not self._results:
            raise RuntimeError("FakeTestRunner result queue exhausted")
        return self._results.pop(0)


class MemoryTraceSink:
    """In-memory TraceSink recording emitted TraceEvents."""

    def __init__(self) -> None:
        self.events: list[TraceEvent] = []

    def emit(self, event: TraceEvent) -> None:
        self.events.append(event)
