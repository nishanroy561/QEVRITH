from pathlib import Path

from src.core.guardrails import (
    apply_exact_edit,
    check_test_file_protection,
    is_hidden_workspace_path,
    validate_workspace_path,
)
from src.schemas import (
    EditFileRequest,
    EditFileResult,
    ListFilesRequest,
    ListFilesResult,
    ReadFileRequest,
    ReadFileResult,
    ToolExecutionError,
)


class LocalWorkspace:
    """Sandboxed local filesystem Workspace adapter."""

    def __init__(self, workspace_root: Path, *, protect_tests_dir: bool = True) -> None:
        self.workspace_root = workspace_root.resolve()
        self.protect_tests_dir = protect_tests_dir

    def _resolve_relative(self, raw_path: str) -> tuple[str, Path]:
        normalized = validate_workspace_path(raw_path)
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
            if is_hidden_workspace_path(rel):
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
        check_test_file_protection(norm, protect_tests_dir=self.protect_tests_dir)

        existing: str | None = None
        if target.exists():
            if not target.is_file():
                raise ToolExecutionError("file_not_found", f"not a regular file: {request.path}")
            existing = target.read_text(encoding="utf-8")

        candidate, created, replacements = apply_exact_edit(
            existing,
            path=norm,
            old_str=request.old_str,
            new_str=request.new_str,
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(candidate, encoding="utf-8")
        return EditFileResult(path=norm, created=created, replacements=replacements)
