---
title: Experiment Log
type: experiments
status: active
created: 2026-12-23
updated: 2026-12-23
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

## Related

- [[index|Wiki Index]]
- [[architecture/overview|Architecture Overview]]
