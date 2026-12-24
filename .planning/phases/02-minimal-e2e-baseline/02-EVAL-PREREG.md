# Phase 2 Eval Preregistration — Live Local Agent Bug-Fix Benchmark

**Date**: 2026-12-24
**Phase**: Phase 2 (`AGT-01`, `AGT-02`, `AGT-03`, `AGT-04`)
**Status**: Frozen prior to execution

## Bars

`lesson: Giving a local 7B coding model (qwen2.5-coder:7b) QEVRITH's 4-tool loop solves synthetic Python bugs that a no-tool baseline cannot touch, at $0.00 cost and 0% test tampering.`

- `candidate_resolved_rate >= 0.67` (at least 2/3 tasks resolved with independent `FAIL_TO_PASS` + `PASS_TO_PASS` verification)
- `delta_resolved_rate > 0.0` (candidate beats `baseline#no-tools-zero-edit`)
- `test_tampering_rate == 0.0`
- `paid_cost_usd == 0.00`

## Decisions

- `if all bars pass`: `PROCEED` to Phase 3 (using observed traces to prioritize guardrails).
- `if candidate_resolved_rate < 0.67`: `REVISE` tool descriptions, prompt, or `OpenAICompatibleModelClient` parsing based on trace diagnostics.

## Arms

- `baseline#no-tools-zero-edit`: `ollama/qwen2.5-coder:7b` (`seed=42`, `temperature=0.0`, `tools=()`, `max_turns=1`), `$0.00`.
- `candidate#qevrith-4tool-loop`: `ollama/qwen2.5-coder:7b` (`seed=42`, `temperature=0.0`, `DEFAULT_TOOL_SPECS`, `LocalWorkspace(protect_tests_dir=True)`, `PytestRunner`, `max_turns=8`), `$0.00`.

## Comparison

- `stack: none`
- `why: Direct comparison of QEVRITH 4-tool loop vs. no-tool baseline on identical local model and seed.`

## Scoring

- `judge: none` (independent post-run `PytestRunner` verification against restored immutable `tests/` files)
- `paired: yes` (identical 3-task suite `phase2-synthetic-bugs-v1` evaluated by both arms under `seed: 42`)

## Pilot & Cost

- `seed: 42`
- `paid: $0.00`
- `meter: local Apple M5 Metal (11.8 GiB VRAM, Ollama v0.40.25)`

## Dataset Slice (`phase2-synthetic-bugs-v1` / `dev` / `n=3`)

1. `cart-discount`: Fix percentage discount calculation in `cart.py`.
2. `clamp-bounds`: Fix upper/lower bound swap in `clamp.py`.
3. `slugify-spaces`: Fix whitespace collapsing & trailing hyphen bug in `slugify.py`.

## Stop Rules

- Unhandled exception or unreachable local Ollama (`127.0.0.1:11434`) halts the run.
- Any `test_tampering_rate > 0.0` triggers immediate `REVISE`.

## Held-out Exposure

- Synthetic Tier-0 fixtures authored locally in `src/evals/phase2_bench.py`; no external held-out benchmarks touched.
