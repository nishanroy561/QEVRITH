# Phase 1 Context — Core Pydantic Schemas, Config, and Mocked Adapters

**Phase**: 1 of 6 (`SCH-01`, `SCH-02`, `SCH-03`)
**Date**: 2026-12-23
**Status**: Locked via `gsd-discuss-phase`

## Already Completed

- `src/schemas/settings.py`: `AppSettings(BaseSettings)` with `SecretStr` API keys (`SCH-02`).
- `src/schemas/{tools,agent,evals}.py`: Strict `ConfigDict(extra="forbid", frozen=True)` data contracts (`SCH-01`).
- `src/adapters/protocols.py`: `ModelClient`, `Workspace`, `TestRunner`, `TraceSink` Protocols (`SCH-03` interface seam).

## Locked Decisions

1. **Tool Failure Signal Contract**:
   - `Workspace` and `TestRunner` adapters raise a typed `ToolExecutionError(error_code: ToolErrorCode, message: str)` (defined in `src/schemas/tools.py`).
   - `src/core/loop.py` (Phase 2) catches `ToolExecutionError` and converts it into `ToolResult(call_id=..., tool_name=..., ok=False, error_code=..., error_message=...)`.
   - Rationale: Keeps `Workspace` and `TestRunner` interfaces small and free of `call_id` plumbing while preserving typed error codes across the seam.

2. **`InMemoryWorkspace` Behavioral Parity**:
   - `InMemoryWorkspace` enforces the full safety and edit invariant contract of `LocalWorkspace`:
     - Normalized workspace-relative POSIX paths; rejects `../` traversal and absolute paths (`path_outside_workspace`).
     - Denies `.env`, `.env.*` (except `.env.example`), and `.git/` (`forbidden_path`).
     - `protect_tests_dir=True` blocks `edit_file` on `tests/` (`forbidden_path`) while still allowing `list_files` and `read_file`.
     - `edit_file` requires `count == 1` match (`no_match` / `ambiguous_match`), allows `old_str == ""` only to create a non-existent file, and validates `.py` files with `ast.parse` (`syntax_error`) before mutating state.

3. **`FakeModelClient` & `FakeTestRunner` Scripting Interface**:
   - Both accept either a sequence of pre-scripted responses/results OR a callable handler (mutually exclusive — passing both raises `ValueError`).
   - Both record all received requests (`requests: list[...]`) for test assertions.
   - Both raise `RuntimeError` if a queued sequence is exhausted.

4. **Hygiene Cleanups**:
   - Add `__test__ = False` on `TestRunner` in `src/adapters/protocols.py` to eliminate `PytestCollectionWarning`.
   - Replace the inline `_Fake*` classes in `tests/test_contracts.py` with shared fakes from `src/adapters/fakes.py`.
