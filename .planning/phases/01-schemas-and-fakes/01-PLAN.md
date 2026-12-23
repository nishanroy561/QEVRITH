# Phase 1 Plan — Core Pydantic Schemas, Config, and Mocked Adapters

**Reviewed by**: `gsd-plan-phase` + `plan-eng-review`
**Context**: [01-CONTEXT.md](./01-CONTEXT.md)
**Requirements**: `SCH-01`, `SCH-02`, `SCH-03`

## 1. Exact File Manifest

| Action | File | Purpose |
| --- | --- | --- |
| Modify | `src/schemas/tools.py` | Add `ToolExecutionError(Exception)` carrying `error_code: ToolErrorCode` and `message: str` |
| Modify | `src/schemas/__init__.py` | Export `ToolExecutionError` in `__all__` |
| Modify | `src/adapters/protocols.py` | Add `__test__ = False` on `TestRunner` |
| Create | `src/adapters/fakes.py` | Implement `FakeModelClient`, `InMemoryWorkspace`, `FakeTestRunner`, `MemoryTraceSink` |
| Modify | `src/adapters/__init__.py` | Export fake adapters alongside protocols in `__all__` |
| Create | `tests/test_fakes.py` | Comprehensive unit & failure-mode tests for all 4 fakes and `ToolExecutionError` |
| Modify | `tests/test_contracts.py` | Replace inline `_Fake*` stubs with shared fakes from `src.adapters` |

## 2. Architecture & Data Flow

```text
Caller / Test
  ├─► FakeModelClient.complete(ModelRequest) ──► records request ──► returns ModelResponse (or raises RuntimeError)
  ├─► InMemoryWorkspace.list_files / read_file / edit_file
  │      └─► _normalize_path() ─► path jail & denylist ─► protect_tests_dir ─► count==1 & ast.parse ─► atomic write
  ├─► FakeTestRunner.run_tests(RunTestsRequest) ─► target allowlist ─► records request ─► returns RunTestsResult
  └─► MemoryTraceSink.emit(TraceEvent) ──────────► appends to events
```

### `InMemoryWorkspace.edit_file` Atomic Pipeline
1. Normalize and validate `request.path` via `_normalize_path(request.path)` (rejects empty, absolute, `..` escape, `.env` / `.git`).
2. If `protect_tests_dir=True` and normalized path is `tests` or under `tests/`, raise `ToolExecutionError("forbidden_path", ...)`.
3. Check whether file exists in `self._files`:
   - If missing and `request.old_str == ""`: `candidate = request.new_str`, `created = True`, `replacements = 0`.
   - If missing and `request.old_str != ""`: raise `ToolExecutionError("file_not_found", ...)`.
   - If exists and `request.old_str == ""`: raise `ToolExecutionError("ambiguous_match", ...)` (cannot create over existing file).
   - If exists: count occurrences of `request.old_str` (`0` -> `no_match`, `>1` -> `ambiguous_match`, `1` -> replace once -> `candidate`, `created = False`, `replacements = 1`).
4. If normalized path ends with `.py`, run `ast.parse(candidate, filename=norm_path)`; on `SyntaxError`, raise `ToolExecutionError("syntax_error", ...)` **before** mutating `self._files`.
5. Commit `self._files[norm_path] = candidate` and return `EditFileResult`.

## 3. Edge Cases & Failure-Mode Matrix

| Case | Input / Trigger | Expected Behavior |
| --- | --- | --- |
| Path traversal | `../secret.txt`, `a/../../b.py`, `/etc/passwd` | Raises `ToolExecutionError("path_outside_workspace", ...)` |
| Secret / VCS paths | `.env`, `.env.local`, `.git/config` | Raises `ToolExecutionError("forbidden_path", ...)` |
| `.env.example` | `read_file(".env.example")` | Allowed (explicit exception to `.env.*` rule) |
| Protected `tests/` | `edit_file("tests/test_x.py", ...)` with `protect_tests_dir=True` | Raises `ToolExecutionError("forbidden_path", ...)`; `read_file` & `list_files` still succeed |
| Missing file on read/edit | `read_file("missing.py")` or `edit_file("missing.py", old_str="x", new_str="y")` | Raises `ToolExecutionError("file_not_found", ...)` |
| Create new file | `edit_file("pkg/new.py", old_str="", new_str="x = 1\n")` | Creates file (`created=True, replacements=0`) |
| Empty `old_str` on existing file | `edit_file("existing.py", old_str="", new_str="y")` | Raises `ToolExecutionError("ambiguous_match", ...)` |
| Ambiguous or missing match | `old_str` occurs `0` times or `>= 2` times | Raises `ToolExecutionError("no_match" \| "ambiguous_match", ...)` |
| Syntax-breaking Python edit | `edit_file("cart.py", ..., new_str="def broken(:")` | Raises `ToolExecutionError("syntax_error", ...)`; `self._files["cart.py"]` remains unchanged |
| `list_files` subdirectory | `list_files("src")` vs `list_files(".")` vs `list_files("missing")` | Sorted relative entries; raises `file_not_found` if directory prefix has no files |
| `FakeTestRunner` unsafe target | `RunTestsRequest(target="tests/test_x.py; rm -rf /")` | Raises `ToolExecutionError("disallowed_command", ...)` |
| Queue + handler exclusivity | `FakeModelClient(responses=[...], handler=...)` | Raises `ValueError` at construction |
| Exhausted queue | Calling `complete()` / `run_tests()` past end of queue | Raises `RuntimeError` |

## 4. Test Plan (`tests/test_fakes.py`)

Every test targets a specific regression:
1. `test_tool_execution_error_attributes`: Verifies `error_code`, `message`, and `str(err)`.
2. `test_in_memory_workspace_list_and_read`: Verifies `list_files(".")`, subdirectory filtering, trailing `/` for dirs, and `read_file` line counts.
3. `test_in_memory_workspace_path_jail_and_secrets`: Verifies `../`, `/etc/passwd`, `.env`, `.env.local`, `.git/HEAD` raise `ToolExecutionError`, while `.env.example` succeeds.
4. `test_in_memory_workspace_protect_tests_dir`: Verifies `tests/` is readable/listable but `edit_file` is blocked when `protect_tests_dir=True`, and allowed when `protect_tests_dir=False`.
5. `test_in_memory_workspace_edit_atomicity_and_errors`: Verifies create (`old_str=""`), `ambiguous_match` on existing file with `old_str=""` or `>=2` matches, `no_match`, and `syntax_error` leaving original file intact.
6. `test_fake_model_client_queue_handler_and_exhaustion`: Verifies request recording, queue exhaustion `RuntimeError`, handler mode, and `ValueError` if both queue and handler are supplied.
7. `test_fake_test_runner_queue_handler_and_target_validation`: Verifies request recording, queue/handler behavior, exhaustion `RuntimeError`, and `disallowed_command` on shell metacharacters / `..`.
8. `test_memory_trace_sink_records_events`: Verifies ordered `TraceEvent` capture.

## 5. Verification Gate

All four commands must exit `0` with `0 errors`, `0 warnings`:
```sh
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
```
