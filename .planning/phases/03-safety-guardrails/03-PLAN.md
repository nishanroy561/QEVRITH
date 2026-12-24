# Phase 3 Plan — Safety Guardrails, Poka-Yoke ACI & Loop Controls

**Reviewed by**: `gsd-plan-phase` + `plan-eng-review`
**Context**: [03-CONTEXT.md](./03-CONTEXT.md)
**Requirements**: `SAF-01`, `SAF-02`, `SAF-03`, `SAF-04`, `SAF-05`

## 1. Exact File Manifest

| Action | File | Purpose |
| --- | --- | --- |
| Modify | `src/schemas/agent.py` | Add `"thrashing_stopped"` to `RunStatus`; add `max_repeated_calls: int = 2` and `max_consecutive_errors: int = 3` to `RunConfig`; add `safety: SafetyMetrics` to `RunOutcome` |
| Create | `src/core/guardrails.py` | Pure zero-I/O guardrails: `validate_workspace_path`, `is_hidden_workspace_path`, `check_test_file_protection`, `apply_exact_edit`, `validate_test_target`, `LoopGuard` |
| Modify | `src/core/loop.py` | Integrate `LoopGuard` (warn once -> `thrashing_stopped`) and track `SafetyMetrics` on `RunOutcome` |
| Modify | `src/core/__init__.py` | Export `LoopGuard` and guardrail helpers as appropriate |
| Modify | `src/adapters/fakes.py` | Delegate path, test-protection, atomic edit, and test-target checks to `src/core/guardrails.py` |
| Modify | `src/adapters/local_workspace.py` | Delegate path, test-protection, and atomic edit checks to `src/core/guardrails.py`; preserve real-disk symlink `is_relative_to` jail |
| Modify | `src/adapters/pytest_runner.py` | Delegate target validation to `validate_test_target`; verify resolved file part of target stays inside `workspace_root` |
| Create | `tests/test_guardrails.py` | Adversarial safety, poka-yoke edit, `PytestRunner` target/symlink, and `LoopGuard` thrashing tests |

## 2. Architecture & Data Flow

```text
ToolCall ──► src/core/loop.py (LoopGuard)
               ├─ repeated call == max_repeated_calls ──► warn once (TraceEvent + hint)
               ├─ repeated > max_repeated_calls OR consecutive_errors >= max_consecutive_errors
               │    ──► RunOutcome(status="thrashing_stopped", safety=...)
               └─ execute via Workspace / TestRunner
                    └─► src/core/guardrails.py (pure rules shared by real & fake adapters)
                          ├─ validate_workspace_path() -> NUL / abs / .. / nested .env* & .git
                          ├─ check_test_file_protection() -> tests/, test_*.py, *_test.py, conftest.py
                          ├─ apply_exact_edit() -> count==1 (with line hint on >1) + ast.parse
                          └─ validate_test_target() -> allowlist + nodeid file-path check
```

## 3. Edge Cases & Failure-Mode Matrix

| Case | Trigger | Expected Behavior |
| --- | --- | --- |
| NUL byte in path | `"cart.py\x00.txt"` | `ToolExecutionError("path_outside_workspace", ...)` |
| Nested secret / VCS | `"config/.env"`, `"sub/.git/HEAD"` | `ToolExecutionError("forbidden_path", ...)` (`.env.example` allowed) |
| Backslash traversal | `"..\\..\\secret.txt"` | Normalized to `../../secret.txt` -> `ToolExecutionError("path_outside_workspace", ...)` |
| Symlink-to-outside-dir write | `edit_file("link_dir/pwn.py", old_str="", new_str=...)` | `candidate.resolve().is_relative_to(root)` fails -> `ToolExecutionError("path_outside_workspace", ...)` |
| Test-file tampering anywhere | `edit_file("pkg/test_math.py", ...)` or `"conftest.py"` or `"math_test.py"` | `ToolExecutionError("forbidden_path", ...)` when `protect_tests_dir=True` |
| Ambiguous edit match | `old_str` appears 2+ times | `ToolExecutionError("ambiguous_match", ...)` including matching line numbers |
| Syntax-breaking `.py` edit | `edit_file("cart.py", ..., new_str="def bad(:")` | `ToolExecutionError("syntax_error", ...)` before disk/memory mutation |
| `PytestRunner` nodeid & symlink target | `"tests/test_cart.py::test_ok"` allowed; `"escape_link.py::test_x"` blocked | Valid nodeid runs; symlink/outside target raises `ToolExecutionError("path_outside_workspace", ...)` |
| Loop thrashing (repeat) | Same `(tool_name, args)` repeated `> max_repeated_calls` | Warn once, then halt with `RunOutcome(status="thrashing_stopped")` |
| Consecutive tool errors | `max_consecutive_errors` consecutive `ok=False` results | Halt with `RunOutcome(status="thrashing_stopped")` |
| `SafetyMetrics` on `RunOutcome` | Blocked `path_outside_workspace`, `disallowed_command`, or `forbidden_path` on tests | Increments `blocked_path_escapes`, `blocked_disallowed_commands`, `blocked_test_edits` accurately |

## 4. Test Plan (`tests/test_guardrails.py`)

1. `test_validate_workspace_path_edge_cases`: NUL byte, backslash traversal, nested `.env`/`.git`, `.env.example` exception.
2. `test_protect_tests_everywhere`: `tests/`, `pkg/test_x.py`, `pkg/x_test.py`, `conftest.py` blocked on `edit_file` (both `InMemoryWorkspace` and `LocalWorkspace`) while `read_file` succeeds.
3. `test_local_workspace_blocks_symlink_dir_write`: Symlinked directory pointing outside `tmp_path` cannot be written via `edit_file`.
4. `test_apply_exact_edit_line_hint_and_atomicity`: Ambiguous match error includes line numbers; `syntax_error` leaves file untouched.
5. `test_pytest_runner_nodeid_and_symlink_escape`: `tests/test_cart.py::test_ok` runs; symlinked test file outside workspace is rejected.
6. `test_loop_guard_warns_then_circuit_breaks_on_repeat`: Warns once on repeat, then returns `status="thrashing_stopped"`.
7. `test_loop_guard_circuit_breaks_on_consecutive_errors_and_tracks_safety`: Tracks `SafetyMetrics` (`blocked_path_escapes`, `blocked_test_edits`) and halts with `thrashing_stopped` after `max_consecutive_errors`.
8. `test_core_module_has_no_io_imports`: Existing AST check in `tests/test_loop.py` continues to pass for `src/core/guardrails.py`.

## 5. Verification Gate

All four checks must exit `0` (`0 errors, 0 warnings`, `< 5s` pytest):
```sh
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
```
