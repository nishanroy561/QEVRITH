from typing import ClassVar, Protocol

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
    TraceEvent,
)


class ModelClient(Protocol):
    """External LLM provider seam."""

    async def complete(self, request: ModelRequest) -> ModelResponse: ...


class Workspace(Protocol):
    """Sandboxed workspace filesystem seam."""

    def list_files(self, request: ListFilesRequest) -> ListFilesResult: ...

    def read_file(self, request: ReadFileRequest) -> ReadFileResult: ...

    def edit_file(self, request: EditFileRequest) -> EditFileResult: ...


class TestRunner(Protocol):
    """Allowlisted test execution seam."""

    __test__: ClassVar[bool] = False

    def run_tests(self, request: RunTestsRequest) -> RunTestsResult: ...


class TraceSink(Protocol):
    """Observability sink seam for tool calls and loop events."""

    def emit(self, event: TraceEvent) -> None: ...
