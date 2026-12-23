from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

ToolName = Literal["list_files", "read_file", "edit_file", "run_tests"]

ToolErrorCode = Literal[
    "path_outside_workspace",
    "forbidden_path",
    "file_not_found",
    "ambiguous_match",
    "no_match",
    "syntax_error",
    "disallowed_command",
    "timeout",
    "execution_error",
]


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ToolExecutionError(Exception):
    """Typed failure raised by Workspace and TestRunner adapters."""

    def __init__(self, error_code: ToolErrorCode, message: str) -> None:
        self.error_code: ToolErrorCode = error_code
        self.message: str = message
        super().__init__(f"{error_code}: {message}")


class ListFilesRequest(_StrictModel):
    """Arguments for listing files inside the workspace."""

    path: str = "."


class ReadFileRequest(_StrictModel):
    """Arguments for reading a single file inside the workspace."""

    path: str = Field(min_length=1)


class EditFileRequest(_StrictModel):
    """Arguments for exact-match string replacement or file creation."""

    path: str = Field(min_length=1)
    old_str: str
    new_str: str

    @model_validator(mode="after")
    def _reject_noop_edit(self) -> Self:
        if self.old_str == self.new_str:
            raise ValueError("old_str and new_str must differ")
        return self


class RunTestsRequest(_StrictModel):
    """Arguments for running the allowlisted test command."""

    target: str | None = None


class ListFilesResult(_StrictModel):
    """Sorted workspace-relative entries returned by list_files."""

    entries: tuple[str, ...]


class ReadFileResult(_StrictModel):
    """File contents returned by read_file."""

    path: str = Field(min_length=1)
    content: str
    line_count: int = Field(ge=0)


class EditFileResult(_StrictModel):
    """Outcome of a single edit_file operation."""

    path: str = Field(min_length=1)
    created: bool
    replacements: int = Field(ge=0)


class RunTestsResult(_StrictModel):
    """Outcome of a single run_tests execution."""

    exit_code: int
    passed: bool
    output: str
    truncated: bool = False
    duration_seconds: float = Field(ge=0.0)


ToolCallInput = ListFilesRequest | ReadFileRequest | EditFileRequest | RunTestsRequest
ToolResultPayload = ListFilesResult | ReadFileResult | EditFileResult | RunTestsResult

_EXPECTED_INPUT_TYPES: dict[ToolName, type[BaseModel]] = {
    "list_files": ListFilesRequest,
    "read_file": ReadFileRequest,
    "edit_file": EditFileRequest,
    "run_tests": RunTestsRequest,
}

_EXPECTED_RESULT_TYPES: dict[ToolName, type[BaseModel]] = {
    "list_files": ListFilesResult,
    "read_file": ReadFileResult,
    "edit_file": EditFileResult,
    "run_tests": RunTestsResult,
}


class ToolCall(_StrictModel):
    """Validated tool invocation requested by the model."""

    call_id: str = Field(min_length=1)
    tool_name: ToolName
    arguments: ToolCallInput

    @model_validator(mode="after")
    def _check_arguments_match_tool_name(self) -> Self:
        expected_type = _EXPECTED_INPUT_TYPES[self.tool_name]
        if not isinstance(self.arguments, expected_type):
            raise ValueError(
                f"tool_name={self.tool_name!r} requires {expected_type.__name__}, "
                f"got {type(self.arguments).__name__}"
            )
        return self


class ToolResult(_StrictModel):
    """Validated result returned to the model after executing a ToolCall."""

    call_id: str = Field(min_length=1)
    tool_name: ToolName
    ok: bool
    payload: ToolResultPayload | None = None
    error_code: ToolErrorCode | None = None
    error_message: str | None = None

    @model_validator(mode="after")
    def _check_result_consistency(self) -> Self:
        if self.ok:
            expected_type = _EXPECTED_RESULT_TYPES[self.tool_name]
            if not isinstance(self.payload, expected_type):
                raise ValueError(
                    f"ok=True for {self.tool_name!r} requires {expected_type.__name__} payload"
                )
            if self.error_code is not None or self.error_message is not None:
                raise ValueError("ok=True cannot include error_code or error_message")
        else:
            if self.payload is not None:
                raise ValueError("ok=False cannot include a payload")
            if self.error_code is None or not self.error_message:
                raise ValueError("ok=False requires both error_code and error_message")
        return self
