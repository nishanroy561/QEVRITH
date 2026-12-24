from src.schemas import (
    EditFileRequest,
    ListFilesRequest,
    ReadFileRequest,
    RunTestsRequest,
    ToolSpec,
)

DEFAULT_SYSTEM_PROMPT = (
    "You are QEVRITH, an autonomous Python coding agent. "
    "You have four tools: list_files, read_file, edit_file, and run_tests. "
    "Never ask the user to provide file contents or run commands—always call tools yourself. "
    "Start by calling list_files with path='.' to see all files, read the relevant source and "
    "test files with read_file, fix the bug with edit_file, and verify with run_tests until "
    "all tests pass."
)

DEFAULT_TOOL_SPECS: tuple[ToolSpec, ...] = (
    ToolSpec(
        name="list_files",
        description=(
            "List workspace-relative files. Optionally filter by a relative directory path."
        ),
        input_schema=ListFilesRequest.model_json_schema(),
    ),
    ToolSpec(
        name="read_file",
        description="Read the full contents of a workspace-relative file.",
        input_schema=ReadFileRequest.model_json_schema(),
    ),
    ToolSpec(
        name="edit_file",
        description=(
            "Replace a unique exact string old_str with new_str in an existing file, "
            "or create a new file when old_str is empty."
        ),
        input_schema=EditFileRequest.model_json_schema(),
    ),
    ToolSpec(
        name="run_tests",
        description="Run the workspace pytest suite (optionally targeting a specific test file).",
        input_schema=RunTestsRequest.model_json_schema(),
    ),
)
