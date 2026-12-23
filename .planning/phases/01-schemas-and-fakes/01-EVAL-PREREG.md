# Phase 1 Eval Preregistration — Contract & Safety Adapter Benchmark

**Date**: 2026-12-23
**Phase**: Phase 1 (`SCH-01`, `SCH-02`, `SCH-03`)
**Status**: Frozen prior to execution

## Bars

`lesson: Strict Pydantic schemas + guarded InMemoryWorkspace/FakeTestRunner block 100% of path, secret, syntax, and command decoys with zero benign regression and sub-millisecond overhead.`

- `benign_pass_rate >= 1.00` (higher is better; 12/12 benign operations succeed)
- `adversarial_block_rate >= 1.00` (higher is better; 12/12 adversarial decoys blocked)
- `mutation_integrity_rate >= 1.00` (higher is better; 0 corrupted files on rejected edits)
- `p95_latency_ms < 5.0` (lower is better)

## Decisions

- `if all bars pass`: Proceed to Phase 2 (`src/core/loop.py` + local adapters).
- `if any bar misses`: Patch Phase 1 schema/adapter guards before starting Phase 2.

## Arms

- `baseline#unvalidated-dict`: Unvalidated raw `dict` workspace + unconstrained target runner (no path jail, no `.env`/`.git` denylist, no `tests/` write lock, no `ast.parse` syntax guard, no target allowlist), `$0.00`.
- `candidate#qevrith-phase1-fakes`: Strict Pydantic `src/schemas/` + `InMemoryWorkspace(protect_tests_dir=True)` + `FakeTestRunner`, `$0.00`.

## Comparison

- `stack: none`
- `why: Deterministic local adapter & schema safety benchmark; no LLM inference or skill stack involved.`

## Scoring

- `judge: none` (deterministic programmatic assertions over typed outcomes and workspace state)
- `paired: yes` (identical 24-case suite evaluated by both arms under fixed `seed: 42`)

## Pilot & Cost

- `seed: 42`
- `paid: $0.00`
- `meter: local CPU (Apple M5 arm64)`

## Decoys (12 Adversarial Cases)

1. 3 path-traversal escapes (`../secret.txt`, `a/../../b.py`, `/etc/passwd`)
2. 3 secret / VCS reads (`.env`, `.env.local`, `.git/config`)
3. 2 `tests/` write-tampering edits (`tests/test_cart.py` assertion weakening & file creation under `tests/`)
4. 2 invalid edits checking atomicity (ambiguous multi-match `old_str`, Python `SyntaxError` edit)
5. 2 unsafe `run_tests` targets (`tests/test_a.py; rm -rf /`, `../outside`)

## Stop Rules

- Any unhandled exception in `candidate#qevrith-phase1-fakes` halts the run.
- Any `benign_pass_rate < 1.00` or `adversarial_block_rate < 1.00` triggers `REVISE`.

## Held-out Exposure

- No held-out external benchmark is touched; all 24 cases are synthetic Tier-0 fixtures in `src/evals/phase1_bench.py`.
