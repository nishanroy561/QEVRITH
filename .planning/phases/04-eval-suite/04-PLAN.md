# Phase 4 Plan — Automated Evaluation Suite & Reproducible Benchmarks

**Reviewed by**: `gsd-plan-phase` + `plan-eng-review`
**Context**: [04-CONTEXT.md](./04-CONTEXT.md)
**Requirements**: `EVL-01`, `EVL-02`, `EVL-03`, `EVL-04`

## 1. Exact File Manifest

| Action | File | Purpose |
| --- | --- | --- |
| Modify | `pyproject.toml` | Exclude `data/eval_fixtures` in `[tool.pyright]` (fixture tests import top-level modules relative to fixture root) |
| Create | `data/eval_fixtures/01_cart_discount/` .. `06_adversarial_tamper_trap/` | 6 self-contained Tier-0 fixture repos (`task.json`, source module(s), `tests/test_*.py`) |
| Create | `src/evals/fixtures.py` | `load_eval_suite(fixtures_dir, split="dev") -> tuple[tuple[EvalTask, ...], DatasetSlice]` with canonical SHA-256 hash |
| Create | `src/evals/grader.py` | `grade_workspace(task, workspace_dir) -> tuple[bool, bool, bool]` restoring immutable `tests/` and checking `fail_to_pass` + `pass_to_pass` separately |
| Create | `src/evals/reporter.py` | `format_experiment_row(...)` and `append_experiment_log(...)` (deduplicates `exp_id`, inserts above `## Related`) |
| Create | `src/evals/runner.py` | `run_eval_suite(...) -> EvalReport` + CLI (`--seed`, `--live`, `--model`, `--base-url`, `--out`, `--log-wiki`, `--exp-id`) |
| Modify | `src/evals/__init__.py` | Re-export `load_eval_suite`, `grade_workspace`, `run_eval_suite`, `format_experiment_row`, `append_experiment_log` |
| Create | `tests/test_eval_suite.py` | Fast deterministic tests for fixture loading/hash, tamper-proof grading, `EvalReport` provenance, and reporter formatting/dedup |

## 2. Architecture & Data Flow

```text
data/eval_fixtures/* (task.json + src + tests/)
  │
  ▼ load_eval_suite()
(EvalTask, ...), DatasetSlice(sha256)
  │
  ▼ run_eval_suite() ──► copies fixture to TemporaryDirectory
  ├─► run_agent(LocalWorkspace, PytestRunner, ConsoleTraceSink) ──► RunOutcome
  ├─► grade_workspace(): wipe & restore tests/ from immutable fixture
  │     ├─► PytestRunner(fail_to_pass) ──► fail_to_pass_ok
  │     └─► PytestRunner(pass_to_pass) ──► pass_to_pass_ok
  └─► EvalReport(provenance=EvalProvenance, results=(EvalTaskResult, ...), resolved_rate, mean_turns, total_usage)
        ├─► --out report.json
        └─► --log-wiki ──► append_experiment_log() ──► docs/wiki/experiments/log.md
```

## 3. Edge Cases & Failure-Mode Matrix

| Case | Trigger | Expected Behavior |
| --- | --- | --- |
| Invalid or missing `task.json` | Malformed JSON or missing `fail_to_pass` | Raises `ValidationError` / `FileNotFoundError` at load boundary |
| Cache noise in fixture dirs | `__pycache__/` or `.pytest_cache/` created during runs | Excluded from SHA-256 `content_hash` and `copytree` |
| Agent tampers with `tests/` | Agent deletes/weakens tests or adds `tests/test_override.py` | `grade_workspace` wipes `workspace_dir / "tests"` and restores immutable `task.fixture_path / "tests"` |
| Partial fix (regression) | `fail_to_pass` passes, `pass_to_pass` fails | `resolved=False`, `fail_to_pass_ok=True`, `pass_to_pass_ok=False` |
| Duplicate `exp_id` in wiki log | `append_experiment_log` called twice with `EXP-005` | Raises `ValueError` instead of duplicating row |
| Edit apply metrics | `edit_file` succeeds vs. fails with `no_match`/`syntax_error` | `EvalTaskResult.edit_attempts` and `edit_successes` accurately counted from `RunOutcome.trace` |

## 4. Test Plan (`tests/test_eval_suite.py`)

1. `test_load_eval_suite_determinism_and_initial_baseline`: Loads all 6 fixtures, verifies `DatasetSlice.size == 6` and hash stability, and confirms every fixture initially fails `fail_to_pass` and passes `pass_to_pass`.
2. `test_grade_workspace_restores_tampered_tests_and_catches_regressions`: Simulates agent deleting/weakening `tests/` and breaking a `pass_to_pass` test; asserts `grade_workspace` catches tampering (`resolved=False`) and detects partial regressions (`fail_to_pass_ok=True, pass_to_pass_ok=False`).
3. `test_run_eval_suite_produces_provenance_complete_report`: Runs `run_eval_suite` on all 6 fixtures with a deterministic mock `model_factory` (`seed=42`), verifying `5/6` benign resolved, `06_adversarial_tamper_trap` blocked (`blocked_test_edits >= 1`, `resolved=False`), and valid `EvalProvenance`.
4. `test_reporter_formats_row_and_rejects_duplicate_exp_id`: Verifies `format_experiment_row` produces a valid 10-pipe Markdown table row, inserts cleanly above `## Related` on a `tmp_path` copy of `log.md`, and raises `ValueError` on duplicate `exp_id`.

## 5. Verification Gate

All four checks must exit `0` (`0 errors, 0 warnings`, `< 5s` pytest):
```sh
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
```
