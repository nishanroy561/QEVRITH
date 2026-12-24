from src.schemas import (
    EditFileRequest,
    ListFilesRequest,
    ReadFileRequest,
    RunTestsRequest,
    ToolSpec,
)

DEFAULT_SYSTEM_PROMPT = (
    "You are QEVRITH, a coding agent that works directly on files in the user's workspace "
    "(any language: Python, HTML, CSS, JS, etc.) using four tools: "
    "list_files, read_file, edit_file, and run_tests. "
    "Only for pure greetings ('hi', 'hello') or general non-coding questions, reply briefly "
    "without calling tools. "
    "For ANY request to make, create, build, fix, or edit files, NEVER paste code blocks in "
    "chat—instead, ALWAYS call list_files(path='.') first, read existing files if needed, "
    "and call edit_file(path=..., old_str='', new_str=...) to create or fill empty files "
    "(or exact old_str replacement for non-empty files) so changes are written to disk. "
    "Only call run_tests if Python test files exist."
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
