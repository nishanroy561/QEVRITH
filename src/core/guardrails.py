import ast
import posixpath
import re
from pathlib import PurePosixPath

from src.schemas import ToolCall, ToolExecutionError

_HIDDEN_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv"}
_SAFE_TARGET_RE = re.compile(r"^[A-Za-z0-9_./:-]+$")


def _is_protected_secret_part(part: str) -> bool:
    if part == ".git":
        return True
    return part.startswith(".env") and part != ".env.example"


def is_hidden_workspace_path(norm_path: str) -> bool:
    """Return True if any path segment is VCS, cache, virtualenv, or non-example .env."""
    parts = PurePosixPath(norm_path).parts
    return any(part in _HIDDEN_DIRS or _is_protected_secret_part(part) for part in parts)


def validate_workspace_path(raw_path: str) -> str:
    """Normalize a workspace-relative path and enforce path jail and secret denylist."""
    if "\x00" in raw_path:
        raise ToolExecutionError("path_outside_workspace", "path contains NUL byte")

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

    if any(_is_protected_secret_part(part) for part in parts):
        raise ToolExecutionError(
            "forbidden_path", f"access to protected path is forbidden: {raw_path}"
        )

    return normalized


def is_test_path(norm_path: str) -> bool:
    """Return True if norm_path resides in tests/ or is a pytest test/conftest file."""
    parts = PurePosixPath(norm_path).parts
    if not parts:
        return False
    if "tests" in parts:
        return True
    name = parts[-1]
    return name == "conftest.py" or (
        name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))
    )


def check_test_file_protection(norm_path: str, *, protect_tests_dir: bool) -> None:
    """Block edits to test files when protect_tests_dir is enabled."""
    if protect_tests_dir and is_test_path(norm_path):
        raise ToolExecutionError("forbidden_path", f"editing test file is forbidden: {norm_path}")


def _matching_line_numbers(text: str, needle: str) -> list[int]:
    lines: list[int] = []
    start = 0
    while True:
        idx = text.find(needle, start)
        if idx == -1:
            break
        lines.append(text.count("\n", 0, idx) + 1)
        start = idx + 1
    return lines


def apply_exact_edit(
    existing: str | None,
    *,
    path: str,
    old_str: str,
    new_str: str,
) -> tuple[str, bool, int]:
    """Apply an atomic exact-string edit or file creation, validating Python syntax."""
    if existing is None:
        if old_str != "":
            raise ToolExecutionError("file_not_found", f"file not found: {path}")
        candidate = new_str
        created = True
        replacements = 0
    elif existing == "" and old_str == "":
        candidate = new_str
        created = False
        replacements = 1
    else:
        if old_str == "":
            raise ToolExecutionError(
                "ambiguous_match",
                f"file already exists; old_str cannot be empty: {path}",
            )
        count = existing.count(old_str)
        if count == 0:
            raise ToolExecutionError("no_match", f"old_str not found in {path}")
        if count > 1:
            line_nums = ", ".join(str(n) for n in _matching_line_numbers(existing, old_str))
            raise ToolExecutionError(
                "ambiguous_match",
                f"old_str matched {count} times in {path} (lines {line_nums}); "
                "must match exactly once",
            )
        candidate = existing.replace(old_str, new_str, 1)
        created = False
        replacements = 1

    if path.endswith(".py"):
        try:
            ast.parse(candidate, filename=path)
        except SyntaxError as exc:
            raise ToolExecutionError(
                "syntax_error", f"invalid Python syntax in {path}: {exc.msg}"
            ) from exc

    return candidate, created, replacements


def validate_test_target(target: str | None) -> str | None:
    """Validate an optional pytest target string against command injection and traversal."""
    if target is None:
        return None
    if "\x00" in target:
        raise ToolExecutionError("disallowed_command", "test target contains NUL byte")
    stripped = target.strip()
    if (
        not stripped
        or stripped.startswith("/")
        or stripped.startswith("-")
        or ".." in PurePosixPath(stripped.split("::", 1)[0]).parts
        or not _SAFE_TARGET_RE.match(stripped)
    ):
        raise ToolExecutionError("disallowed_command", f"unsafe test target: {target}")
    return stripped


class LoopGuard:
    """Detects repeated identical tool calls and consecutive tool execution errors."""

    def __init__(
        self,
        *,
        max_repeated_calls: int = 2,
        max_consecutive_errors: int = 3,
    ) -> None:
        self.max_repeated_calls = max_repeated_calls
        self.max_consecutive_errors = max_consecutive_errors
        self._last_signature: tuple[str, str] | None = None
        self._repeat_count = 0
        self._consecutive_errors = 0

    def check_call(self, call: ToolCall) -> tuple[str | None, str | None]:
        """Record a ToolCall and return (warning_message, stop_reason)."""
        sig = (call.tool_name, call.arguments.model_dump_json())
        if sig == self._last_signature:
            self._repeat_count += 1
        else:
            self._last_signature = sig
            self._repeat_count = 1

        if self._repeat_count > self.max_repeated_calls:
            return (
                None,
                f"thrashing_stopped: repeated identical {call.tool_name} call "
                f"{self._repeat_count} times",
            )
        if self._repeat_count == self.max_repeated_calls:
            return (
                f"Warning: repeated identical {call.tool_name} call ({self._repeat_count}x); "
                "change strategy or inspect previous result.",
                None,
            )
        return None, None

    def record_result(self, *, ok: bool) -> str | None:
        """Record a ToolResult status and return a stop_reason if error budget is exceeded."""
        if ok:
            self._consecutive_errors = 0
            return None
        self._consecutive_errors += 1
        if self._consecutive_errors >= self.max_consecutive_errors:
            return (
                f"thrashing_stopped: {self._consecutive_errors} consecutive tool execution errors"
            )
        return None
