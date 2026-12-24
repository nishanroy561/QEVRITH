# Phase 3 Summary — Safety Guardrails, Poka-Yoke ACI & Loop Controls

**Status**: Complete
**Date**: 2026-12-24
**Requirements**: `SAF-01`, `SAF-02`, `SAF-03`, `SAF-04`, `SAF-05`

## Delivered

- **Schemas (`src/schemas/agent.py`, `src/schemas/evals.py`)**:
  - Added `"thrashing_stopped"` to `RunStatus`, `max_repeated_calls` & `max_consecutive_errors` to `RunConfig`, and `safety: SafetyMetrics` to `RunOutcome`.
- **Shared Pure Guardrails (`src/core/guardrails.py`)**:
  - `validate_workspace_path` & `is_hidden_workspace_path` (NUL byte, backslash traversal, nested `.env*`/`.git` denylist with `.env.example` allowed).
  - `check_test_file_protection` (blocks `tests/`, `test_*.py`, `*_test.py`, `conftest.py` anywhere when `protect_tests_dir=True`).
  - `apply_exact_edit` (atomic exact-match replacement with line-number hints on `ambiguous_match` and `ast.parse` syntax guard).
  - `validate_test_target` (allowlist + nodeid support; rejects traversal and shell metacharacters).
  - `LoopGuard` (warns once on repeat, then circuit-breaks with `thrashing_stopped` on continued repetition or consecutive errors).
- **Consolidated Adapters & Loop (`src/adapters/`, `src/core/loop.py`)**:
  - Consolidated `InMemoryWorkspace`, `FakeTestRunner`, `LocalWorkspace`, and `PytestRunner` onto `src/core/guardrails.py` (eliminating duplicate validation logic) and added symlink target escape protection in `PytestRunner`.
  - Integrated `LoopGuard` and `SafetyMetrics` tracking into `run_agent`.
- **Tests (`tests/test_guardrails.py`)**: Added 7 adversarial safety, symlink-escape, poka-yoke edit, and loop-thrashing tests.

## Verification

- `uv run ruff check .`: Passed (`0` errors)
- `uv run ruff format --check .`: Passed
- `uv run pyright`: Passed (`0 errors, 0 warnings`)
- `uv run pytest`: Passed (`38 passed in 3.14s`)
