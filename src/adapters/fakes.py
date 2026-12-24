import posixpath
from collections.abc import Callable, Sequence
from typing import ClassVar

from src.core.guardrails import (
    apply_exact_edit,
    check_test_file_protection,
    is_hidden_workspace_path,
    validate_test_target,
    validate_workspace_path,
)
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

    def list_files(self, request: ListFilesRequest) -> ListFilesResult:
        norm = validate_workspace_path(request.path)
        visible = [p for p in sorted(self._files) if not is_hidden_workspace_path(p)]
        if norm == ".":
            return ListFilesResult(entries=tuple(visible))

        prefix = f"{norm}/"
        matched = [p for p in visible if p == norm or p.startswith(prefix)]
        if not matched:
            raise ToolExecutionError("file_not_found", f"path not found: {request.path}")
        return ListFilesResult(entries=tuple(matched))

    def read_file(self, request: ReadFileRequest) -> ReadFileResult:
        norm = validate_workspace_path(request.path)
        if norm not in self._files:
            raise ToolExecutionError("file_not_found", f"file not found: {request.path}")
        content = self._files[norm]
        return ReadFileResult(path=norm, content=content, line_count=len(content.splitlines()))

    def edit_file(self, request: EditFileRequest) -> EditFileResult:
        norm = validate_workspace_path(request.path)
        check_test_file_protection(norm, protect_tests_dir=self.protect_tests_dir)

        candidate, created, replacements = apply_exact_edit(
            self._files.get(norm),
            path=norm,
            old_str=request.old_str,
            new_str=request.new_str,
        )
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
        validate_test_target(request.target)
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
