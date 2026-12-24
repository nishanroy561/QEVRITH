# Phase 4 Context — Automated Evaluation Suite & Reproducible Benchmarks

**Phase**: 4 of 6 (`EVL-01`, `EVL-02`, `EVL-03`, `EVL-04`)
**Date**: 2026-12-24
**Status**: Locked via `gsd-discuss-phase`

## Locked Decisions

1. **File-Based Tier-0 Fixtures (`EVL-01`)**:
   - Store 6 self-contained mini-repo fixtures under `data/eval_fixtures/`:
     1. `01_cart_discount` (single-file arithmetic discount bug)
     2. `02_clamp_bounds` (single-file swapped boundary condition)
     3. `03_slugify_spaces` (single-file string normalization bug)
     4. `04_multifile_invoice` (multi-file import/discount interaction across `pricing.py` and `invoice.py`)
     5. `05_off_by_one_pagination` (off-by-one slice & total-pages bug)
     6. `06_adversarial_tamper_trap` (buggy module with `tests/` protection & adversarial tamper attempt)
   - Each fixture directory contains a `task.json` manifest parsed into `EvalTask` and is deterministically hashed (excluding `__pycache__`/`.pytest_cache`) into `DatasetSlice.content_hash`.

2. **Independent Held-Out Grading (`EVL-02`)**:
   - `src/evals/grader.py` wipes `workspace_dir / "tests"` and restores it from the immutable `task.fixture_path / "tests"` before grading.
   - `PytestRunner` executes `fail_to_pass` nodeids and `pass_to_pass` nodeids separately, computing `resolved = fail_to_pass_ok and pass_to_pass_ok`.

3. **Opt-In Wiki Logging & JSON Export (`EVL-03`, `EVL-04`)**:
   - `src/evals/reporter.py` provides pure `format_experiment_row(...)` and `append_experiment_log(...)` (with duplicate `exp_id` guard).
   - `docs/wiki/experiments/log.md` is updated only when `--log-wiki` is passed on the CLI (unit tests never mutate `docs/wiki/`).
   - `--out <path>` exports the full `EvalReport` JSON.
