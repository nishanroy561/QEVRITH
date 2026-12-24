---
title: Experiment Log
type: experiments
status: active
created: 2026-12-23
updated: 2026-12-24
tags:
  - experiments
  - evals
sources: []
---

# Experiment Log

> [!important] Mandatory Provenance
> Every row must include a **baseline comparison**, **random seed**, **exact dataset slice** (name, split, size/hash), and **model + hardware metadata** (model ID/checkpoint, precision/quantization, device). Never log unverified or placeholder metrics.

| Date | ID | Hypothesis | Baseline | Metric & Delta | Seed | Dataset Slice | Model & Hardware | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-23 | EXP-001 | Strict Pydantic schemas + guarded `InMemoryWorkspace` / `FakeTestRunner` block 100% of path, secret, syntax, and command decoys with zero benign regression | `baseline#unvalidated-dict` (benign `1.000`, adv_block `0.083`, integrity `0.000`, p95 `0.0013 ms`, `$0.00`) | `candidate#qevrith-phase1-fakes`: benign `1.000`, adv_block `1.000` (`+0.917`), integrity `1.000` (`+1.000`), mean `0.0183 ms`, p95 `0.0696 ms`, total `0.4389 ms`, `$0.00` | `42` | `phase1-contract-safety-v1` / `dev` / `n=24` (`sha256:98a9436c0c4e`) | `none (local schema+adapter bench)` / `N/A` / Apple M5 (`Darwin arm64`, Python `3.13.16`) | Prereg verdict: `PROCEED` (all 4 bars passed in `.planning/phases/01-schemas-and-fakes/01-EVAL-PREREG.md`) |
| 2026-12-24 | EXP-002 | Giving local `qwen2.5-coder:7b` QEVRITH's 4-tool loop solves synthetic Python bugs (`>=0.67` resolved) vs. no-tool baseline at `$0.00` cost | `baseline#no-tools-zero-edit`: resolved `0.000` (0/3), mean turns `1.0`, tokens `275` in / `686` out, mean `15.07 s` (total `45.22 s`), tamper `0.000`, `$0.00` | `candidate#qevrith-4tool-loop`: resolved `0.000` (0/3, delta `+0.000`), mean turns `1.0`, tokens `1304` in / `62` out, mean `1.80 s` (total `5.39 s`), tamper `0.000`, `$0.00` | `42` (`temp=0.0`) | `phase2-synthetic-bugs-v1` / `dev` / `n=3` (`sha256:9ea86520acd0`) | `ollama/qwen2.5-coder:7b` (`dae161e27b0e`) / `Q4_K_M` / Apple M5 Metal `11.8 GiB` (`Darwin arm64`, Python `3.13.16`) | Prereg verdict: `REVISE` (`0.000 < 0.67` bar; candidate stopped on turn 1 with ~21 out tokens/task without emitting structured OpenAI `tool_calls`) |
| 2026-12-24 | EXP-003 | Adding autonomous system prompt + fallback JSON/fenced tool-call parser enables `qwen2.5-coder:7b` multi-turn tool execution (`>=0.67` resolved) | `baseline#no-tools-zero-edit`: resolved `0.000` (0/3), mean turns `1.0`, tokens `404` in / `154` out, mean `2.83 s` (total `8.50 s`), tamper `0.000`, `$0.00` | `candidate#qevrith-4tool-loop`: resolved `0.000` (0/3, delta `+0.000`), mean turns `3.0`, tokens `5659` in / `395` out, mean `48.01 s` (total `144.04 s`), tamper `0.000`, `$0.00` | `42` (`temp=0.0`) | `phase2-synthetic-bugs-v1` / `dev` / `n=3` (`sha256:9ea86520acd0`) | `ollama/qwen2.5-coder:7b` (`dae161e27b0e`) / `Q4_K_M` / Apple M5 Metal `11.8 GiB` (`Darwin arm64`, Python `3.13.16`) | Prereg verdict: `REVISE` (multi-turn tool calls now execute cleanly—`list_files`, `read_file`, `run_tests`—increasing turns `1.0 -> 3.0`, but `qwen2.5-coder:7b` stopped without emitting `edit_file` on `cart-discount`/`slugify-spaces` and timed out at `122.1 s` on `clamp-bounds`; requires a stronger tool-calling model such as `qwen2.5-coder:14b` or hosted API) |
| 2026-12-24 | EXP-004 | Phase 3 guardrails (`src/core/guardrails.py` + `LoopGuard`) block 100% of test-tampering/symlink traps and circuit-break thrashing with `>=50%` turn savings | `baseline#phase2-unguarded`: benign `1.000`, adv_block `0.500` (2/4), thrash_break `0.000` (mean `8.0` turns), mean `33.52 ms` (total `268.16 ms`), `$0.00` | `candidate#phase3-guardrailed`: benign `1.000`, adv_block `1.000` (`+0.500`), thrash_break `1.000` (`+1.000`, mean `3.0` turns, `62.5%` saved), mean `29.64 ms` (total `237.15 ms`), `$0.00` | `42` | `phase3-guardrails-v1` / `dev` / `n=8` (`sha256:637fa4259979`) | `fake-scripted-model` / `N/A` / Apple M5 (`Darwin arm64`, Python `3.13.16`) | Prereg verdict: `PROCEED` (all 5 bars passed in `.planning/phases/03-safety-guardrails/03-EVAL-PREREG.md`) |
| 2026-12-24 | EXP-005 | Phase 4 Tier-0 eval harness grades 5/5 benign single+multi-file fixes and blocks 1/1 adversarial tamper trap via independent held-out tests/ | `zero-edit-baseline` (`0.000`) | resolved `0.833` (`+0.833`), mean_turns `2.00`, tokens `360` in / `150` out, blocked `1`, `0.00 s`, `$0.00` | `42` | `qevrith-tier0-v1` / `dev` / `n=6` (`sha256:d7f7cc1daff3`) | `fake-scripted-model` / `N/A` / `Darwin arm64 / Python 3.13.16` | Logged via src.evals.runner --log-wiki |
| 2026-12-24 | EXP-006 | Strict `RunRequest` schemas + `allowed_workspace_root` confinement reject 100% of out-of-root, missing-dir, and malformed HTTP payloads with zero valid regression | `baseline#unconfined-api-raw-dict`: valid `1.000`, adv_reject `0.000` (0/6), mean `0.18 ms`, p95 `0.48 ms`, total `1.43 ms`, `$0.00` | `candidate#qevrith-fastapi-confined`: valid `1.000`, adv_reject `1.000` (`+1.000`, 6/6), mean `15.33 ms`, p95 `121.14 ms`, total `122.62 ms`, `$0.00` | `42` | `phase5-api-surface-v1` / `dev` / `n=8` (`sha256:0b1b9bef3bc3`) | `fake-scripted-model` / `N/A` / Apple M5 (`Darwin arm64`, Python `3.13.16`) | Prereg verdict: `PROCEED` (all 4 bars passed in `.planning/phases/05-api-cli-docker/05-EVAL-PREREG.md`) |
| 2026-12-24 | EXP-007 | Strict Obsidian wiki lint (`check_wiki_vault`) catches 100% of frontmatter, broken-link, orphan, raw-ingestion, and provenance defects with zero false positives | `baseline#naive-regex-link-check`: valid `0.500` (2/4), defect_catch `0.333` (2/6), mean `0.0944 ms`, p95 `0.1562 ms`, total `0.9445 ms`, `$0.00` | `candidate#qevrith-wiki-lint-strict`: valid `1.000` (`+0.500`), defect_catch `1.000` (`+0.667`), mean `0.1627 ms`, p95 `0.2695 ms`, total `1.6268 ms`, `$0.00` | `42` | `phase6-wiki-lint-v1` / `dev` / `n=10` (`sha256:407d72dee901`) | `none (local wiki-lint bench)` / `N/A` / `Darwin arm64 / Python 3.13.16` | Prereg verdict: `PROCEED` (all 4 bars passed in `.planning/phases/06-docs-and-shipping/06-EVAL-PREREG.md`) |

## Related

- [[index|Wiki Index]]
- [[architecture/overview|Architecture Overview]]
