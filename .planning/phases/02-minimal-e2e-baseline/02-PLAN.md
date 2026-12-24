# Phase 2 Plan — Minimal Working End-to-End Baseline

**Reviewed by**: `gsd-plan-phase` + `plan-eng-review`
**Context**: [02-CONTEXT.md](./02-CONTEXT.md)
**Requirements**: `AGT-01`, `AGT-02`, `AGT-03`, `AGT-04`

## 1. Exact File Manifest

| Action | File | Purpose |
| --- | --- | --- |
| Modify | `src/schemas/settings.py` | Add `model_base_url: str = "http://localhost:11434/v1"` |
| Modify | `.env.example` | Add `MODEL_BASE_URL=http://localhost:11434/v1` |
| Create | `src/core/tools.py` | `DEFAULT_TOOL_SPECS` (from Pydantic `.model_json_schema()`) and `DEFAULT_SYSTEM_PROMPT` |
| Create | `src/core/loop.py` | Pure bounded `run_agent(task, config, model, workspace, test_runner, trace_sink) -> RunOutcome` |
| Modify | `src/core/__init__.py` | Re-export `run_agent`, `DEFAULT_TOOL_SPECS`, `DEFAULT_SYSTEM_PROMPT` |
| Create | `src/adapters/local_workspace.py` | `LocalWorkspace` implementing `Workspace` with symlink-safe path jail |
| Create | `src/adapters/pytest_runner.py` | `PytestRunner` implementing `TestRunner` (`shell=False`, `[sys.executable, "-m", "pytest", ...]`, timeout, head+tail truncation) |
| Create | `src/adapters/console_trace.py` | `ConsoleTraceSink` implementing `TraceSink` |
| Create | `src/adapters/llm_client.py` | `OpenAICompatibleModelClient` implementing `ModelClient` via `httpx.AsyncClient` |
| Modify | `src/adapters/__init__.py` | Export `LocalWorkspace`, `PytestRunner`, `ConsoleTraceSink`, `OpenAICompatibleModelClient` |
| Create | `tests/fixtures/shopping_cart/cart.py` | Tiny repository with intentional discount calculation bug |
| Create | `tests/fixtures/shopping_cart/tests/test_cart.py` | Failing bug test (`FAIL_TO_PASS`) + passing regression test (`PASS_TO_PASS`) |
| Create | `tests/test_loop.py` | Unit tests for `run_agent` (multi-turn, `ToolExecutionError` recovery, `max_turns`, provider error, purity check) |
| Create | `tests/test_local_adapters.py` | Unit tests for `LocalWorkspace`, `PytestRunner`, `ConsoleTraceSink`, and `OpenAICompatibleModelClient` (`MockTransport`) |
| Create | `tests/test_e2e_shopping_cart.py` | End-to-end test copying `tests/fixtures/shopping_cart/` to `tmp_path` and running `run_agent` with real `LocalWorkspace` + `PytestRunner` + scripted `FakeModelClient` |

## 2. Architecture & Data Flow

```text
TaskPrompt + RunConfig
  │
  ▼
src/core/loop.py :: run_agent()  [pure: zero network/disk/subprocess imports]
  ├─► ModelClient.complete(ModelRequest) ──► ModelResponse(AssistantMessage, stop_reason, TokenUsage)
  │     ├─ if no tool_calls (or stop_reason == "end_turn" & empty tool_calls) ─► TraceEvent("stop") ─► RunOutcome("completed")
  │     └─ if tool_calls:
  │           ├─► TraceEvent("tool_call") ──► TraceSink.emit()
  │           ├─► Workspace.{list_files,read_file,edit_file} / TestRunner.run_tests
  │           │     ├─ ok ──► ToolResult(ok=True, payload=...)
  │           │     └─ ToolExecutionError ──► ToolResult(ok=False, error_code=..., error_message=...)
  │           ├─► TraceEvent("tool_result") ──► TraceSink.emit()
  │           └─► append ToolResultMessage, loop until max_turns ─► RunOutcome("max_turns_reached")
  └─► unexpected ModelClient exception ─► TraceEvent("stop") ─► RunOutcome("error")
```

## 3. Edge Cases & Failure-Mode Matrix

| Case | Trigger | Expected Behavior |
| --- | --- | --- |
| `ModelClient` HTTP 500 / timeout / invalid JSON | `httpx` raises `HTTPError` or malformed JSON | `run_agent` catches exception, emits `TraceEvent(kind="stop")`, returns `RunOutcome(status="error")` with partial `usage`/`trace`/`messages` |
| Malformed tool-call arguments from LLM | LLM emits invalid JSON or schema-violating args for a tool | `OpenAICompatibleModelClient` or loop surfaces `ToolResult(ok=False, error_code="execution_error")` or `RunOutcome(status="error")` without crashing |
| `max_turns` exhausted | Model keeps requesting tools on turn `config.max_turns` | Loop stops after `config.max_turns`, emits `TraceEvent(kind="stop")`, returns `RunOutcome(status="max_turns_reached", turns_used=config.max_turns)` |
| Tool error recovery | `edit_file` raises `ToolExecutionError("no_match", ...)` | Loop converts to `ToolResult(ok=False, error_code="no_match", ...)` and feeds it back so model can recover on next turn |
| Symlink escape on real disk | Symlink inside `workspace_root` points to `/etc/passwd` | `LocalWorkspace` checks `resolved.is_relative_to(root_resolved)` and raises `ToolExecutionError("path_outside_workspace", ...)` |
| `PytestRunner` timeout | Test hangs beyond `timeout_seconds` | `subprocess.TimeoutExpired` caught and raised as `ToolExecutionError("timeout", ...)` |
| Large test output | `pytest` stdout+stderr > `max_output_chars` | Truncated cleanly with head+tail and `truncated=True` |
| `src/core/` purity | AST import inspection in `test_loop.py` | Zero imports of `os`, `subprocess`, `httpx`, `urllib`, `socket` in `src/core/` |

## 4. Test Plan

- **`tests/test_loop.py`**:
  - `test_run_agent_solves_multi_turn_and_traces`: `list_files` -> `read_file` -> `edit_file` -> `run_tests` -> final answer (`status="completed"`, `turns_used=5`, `TokenUsage` summed).
  - `test_run_agent_recovers_from_tool_execution_error`: `edit_file` fails with `no_match` -> model receives `ToolResult(ok=False, error_code="no_match")` and succeeds on retry.
  - `test_run_agent_hits_max_turns`: model never stops requesting tools -> `status="max_turns_reached"`, `turns_used == config.max_turns`.
  - `test_run_agent_handles_model_client_error`: `ModelClient.complete` raises `RuntimeError` -> `status="error"`.
  - `test_core_module_has_no_io_imports`: AST check on `src/core/*.py`.
- **`tests/test_local_adapters.py`**:
  - `LocalWorkspace`: `list_files`, `read_file`, `edit_file` (create, replace, `ast.parse` atomicity, `protect_tests_dir`), and symlink escape rejection.
  - `PytestRunner`: real `pytest` execution on `tmp_path` (passing & failing), target validation (`disallowed_command`), and output truncation.
  - `ConsoleTraceSink`: formats and writes `TraceEvent` lines to a `StringIO` stream.
  - `OpenAICompatibleModelClient`: tested via `httpx.MockTransport` for text response, `tool_calls` parsing, `ToolResultMessage` serialization, and HTTP 500 error handling.
- **`tests/test_e2e_shopping_cart.py`**:
  - Copies `tests/fixtures/shopping_cart/` to `tmp_path`, confirms baseline `pytest` fails on the discount bug, runs `run_agent` with real `LocalWorkspace` + `PytestRunner` + `ConsoleTraceSink` + scripted `FakeModelClient`, and asserts `outcome.status == "completed"` and post-run `pytest` passes `0` failures.

## 5. Verification Gate

All four checks must exit `0` with `0 errors`, `0 warnings`, and `< 5s` test runtime:
```sh
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
```
