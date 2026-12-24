# Phase 2 Summary — Minimal Working End-to-End Baseline

**Status**: Complete
**Date**: 2026-12-23
**Requirements**: `AGT-01`, `AGT-02`, `AGT-03`, `AGT-04`

## Delivered

- **Pure Agent Core (`src/core/`)**:
  - `tools.py`: `DEFAULT_SYSTEM_PROMPT` and `DEFAULT_TOOL_SPECS` derived from Pydantic `.model_json_schema()`.
  - `loop.py`: Pure bounded `run_agent(...) -> RunOutcome` with zero network/disk/subprocess imports, `ToolExecutionError` -> `ToolResult(ok=False)` recovery, and typed `completed` / `max_turns_reached` / `error` exits.
- **Local & LLM Adapters (`src/adapters/`)**:
  - `local_workspace.py`: `LocalWorkspace` with relative-path + symlink escape jail (`is_relative_to`), `.env`/`.git` denylist, `protect_tests_dir`, `count == 1`, and atomic `ast.parse` validation.
  - `pytest_runner.py`: `PytestRunner` (`shell=False`, `[sys.executable, "-m", "pytest", ...]`, target allowlist, timeout, head+tail truncation).
  - `console_trace.py`: `ConsoleTraceSink` formatting turn-by-turn tool-call traces.
  - `llm_client.py`: `OpenAICompatibleModelClient` via `httpx.AsyncClient` defaulting to `http://localhost:11434/v1` (Ollama / vLLM / LM Studio / OpenAI compatible).
- **Tests & Fixture (`tests/`)**:
  - `tests/fixtures/shopping_cart/` (`cart.py` + `tests/test_cart.py`)
  - `tests/test_loop.py`, `tests/test_local_adapters.py`, `tests/test_e2e_shopping_cart.py`

## Verification

- `uv run ruff check .`: Passed (`0` errors)
- `uv run ruff format --check .`: Passed
- `uv run pyright`: Passed (`0 errors, 0 warnings`)
- `uv run pytest`: Passed (`29 passed`, `< 1s`)
