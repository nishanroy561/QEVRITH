# Phase 3 Context — Safety Guardrails, Poka-Yoke ACI & Loop Controls

**Phase**: 3 of 6 (`SAF-01`, `SAF-02`, `SAF-03`, `SAF-04`, `SAF-05`)
**Date**: 2026-12-24
**Status**: Locked via `gsd-discuss-phase`

## Locked Decisions

1. **Loop Thrashing Policy (`SAF-05`)**:
   - **Warn once, then circuit-break**: When the model repeats an identical `(tool_name, arguments)` call, emit a warning on the first repeat (`repeat_count == config.max_repeated_calls`), and if it repeats again (`> config.max_repeated_calls`) OR hits `config.max_consecutive_errors` consecutive tool errors, halt the loop cleanly with `RunStatus="thrashing_stopped"`.
   - `RunOutcome` preserves accumulated `TokenUsage`, `TraceEvent`s, `messages`, and `SafetyMetrics`.

2. **Strict Test & Secret Protection (`SAF-01`, `SAF-02`)**:
   - When `protect_tests_dir=True`, block `edit_file` on `tests/` **and** any `test_*.py`, `*_test.py`, or `conftest.py` at any depth in the workspace (`forbidden_path`), while still allowing `read_file` and `list_files`.
   - Block `.env*` (except `.env.example`) and `.git` at **any** path depth (e.g., `config/.env`, `sub/.git/HEAD`), plus NUL bytes (`\x00`), absolute paths, `..` traversal, and symlink escapes.

3. **Shared Pure Guardrails Module (`src/core/guardrails.py`)**:
   - Consolidate path validation, hidden-path filtering, test-file protection, atomic exact-edit + `ast.parse` syntax checking, test-target validation, and `LoopGuard` into `src/core/guardrails.py` (zero disk/network/subprocess I/O).
   - Both real (`LocalWorkspace`, `PytestRunner`) and fake (`InMemoryWorkspace`, `FakeTestRunner`) adapters call `src/core/guardrails.py`, eliminating mock drift and duplicate logic.
