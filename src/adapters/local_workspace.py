import ast
import posixpath
from pathlib import Path, PurePosixPath

from src.schemas import (
    EditFileRequest,
    EditFileResult,
    ListFilesRequest,
    ListFilesResult,
    ReadFileRequest,
    ReadFileResult,
    ToolExecutionError,
)


def _is_hidden_parts(parts: tuple[str, ...]) -> bool:
    if not parts:
        return False
    first = parts[0]
    if first in {".git", "__pycache__", ".pytest_cache", ".venv"}:
        return True
    return first.startswith(".env") and first != ".env.example"


class LocalWorkspace:
    """Sandboxed local filesystem Workspace adapter."""

    def __init__(self, workspace_root: Path, *, protect_tests_dir: bool = True) -> None:
        self.workspace_root = workspace_root.resolve()
        self.protect_tests_dir = protect_tests_dir

    def _resolve_relative(self, raw_path: str) -> tuple[str, Path]:
        stripped = raw_path.strip().replace("\\", "/")
        if not stripped:
            raise ToolExecutionError("path_outside_workspace", "path must not be empty")
        if stripped.startswith("/"):
            raise ToolExecutionError(
                "path_outside_workspace", f"absolute path not allowed: {raw_path}"
            )

        normalized = posixpath.normpath(stripped)
        parts = PurePosixPath(normalized).parts
        if any(part == ".." for part in parts):
            raise ToolExecutionError(
                "path_outside_workspace", f"path escapes workspace root: {raw_path}"
            )

        if normalized != "." and (
            parts[0] == ".git" or (parts[0].startswith(".env") and parts[0] != ".env.example")
        ):
            raise ToolExecutionError(
                "forbidden_path", f"access to protected path is forbidden: {raw_path}"
            )

        candidate = (self.workspace_root / normalized).resolve()
        if not candidate.is_relative_to(self.workspace_root):
            raise ToolExecutionError(
                "path_outside_workspace", f"path resolves outside workspace root: {raw_path}"
            )
        return normalized, candidate

    def list_files(self, request: ListFilesRequest) -> ListFilesResult:
        norm, target = self._resolve_relative(request.path)
        if not target.exists():
            raise ToolExecutionError("file_not_found", f"path not found: {request.path}")

        if target.is_file():
            return ListFilesResult(entries=(norm,))

        entries: list[str] = []
        for path in sorted(target.rglob("*")):
            if not path.is_file():
                continue
            resolved = path.resolve()
            if not resolved.is_relative_to(self.workspace_root):
                continue
            rel = path.relative_to(self.workspace_root).as_posix()
            if _is_hidden_parts(PurePosixPath(rel).parts):
                continue
            entries.append(rel)

        return ListFilesResult(entries=tuple(sorted(entries)))

    def read_file(self, request: ReadFileRequest) -> ReadFileResult:
        norm, target = self._resolve_relative(request.path)
        if not target.is_file():
            raise ToolExecutionError("file_not_found", f"file not found: {request.path}")
        content = target.read_text(encoding="utf-8")
        return ReadFileResult(path=norm, content=content, line_count=len(content.splitlines()))

    def edit_file(self, request: EditFileRequest) -> EditFileResult:
        norm, target = self._resolve_relative(request.path)
        parts = PurePosixPath(norm).parts
        if self.protect_tests_dir and parts[0] == "tests":
            raise ToolExecutionError(
                "forbidden_path", f"editing tests directory is forbidden: {request.path}"
            )

        exists = target.exists()
        if not exists:
            if request.old_str != "":
                raise ToolExecutionError("file_not_found", f"file not found: {request.path}")
            candidate = request.new_str
            created = True
            replacements = 0
        else:
            if not target.is_file():
                raise ToolExecutionError("file_not_found", f"not a regular file: {request.path}")
            if request.old_str == "":
                raise ToolExecutionError(
                    "ambiguous_match",
                    f"file already exists; old_str cannot be empty: {request.path}",
                )
            existing = target.read_text(encoding="utf-8")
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

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(candidate, encoding="utf-8")
        return EditFileResult(path=norm, created=created, replacements=replacements)
