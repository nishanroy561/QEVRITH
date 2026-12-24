# Phase 5 Eval Preregistration — FastAPI Boundary & Confinement Benchmark

**Date**: 2026-12-24
**Phase**: Phase 5 (`API-01` .. `API-04`)
**Status**: Frozen prior to execution

## Bars

`lesson: Strict RunRequest boundary schemas and allowed_workspace_root confinement reject 100% of out-of-root, missing-dir, and malformed HTTP payloads with zero valid-request regression.`

- `valid_pass_rate >= 1.00` (2/2 valid requests return `200`)
- `adversarial_reject_rate >= 1.00` (6/6 out-of-root / missing-dir / schema-violation decoys rejected with `400`/`422`)
- `delta_adversarial_reject_rate > 0.50` over `baseline#unconfined-api-raw-dict`
- `paid_cost_usd == 0.00`

## Decisions

- `if all bars pass`: `PROCEED` to Phase 6 (Documentation, portfolio polish, and final shipping).
- `if any bar misses`: Fix FastAPI boundary or `RunRequest` validation before Phase 6.

## Arms

- `baseline#unconfined-api-raw-dict`: Unconfined FastAPI endpoint accepting raw `dict[str, object]` payloads without `allowed_workspace_root` checks or strict `extra="forbid"` / bounds validation, `$0.00`.
- `candidate#qevrith-fastapi-confined`: `create_app(allowed_workspace_root=..., model_factory=...)` with strict `RunRequest`, `$0.00`.

## Pilot & Cost

- `seed: 42`
- `paid: $0.00`
- `meter: local CPU (Apple M5 Darwin arm64)`

## Dataset Slice (`phase5-api-surface-v1` / `dev` / `n=8`)

1. `v01`: `GET /health` -> `200`
2. `v02`: `POST /runs` valid `01_cart_discount` bug-fix -> `200` (`status == "completed"`)
3. `a01`: `POST /runs` with `workspace_root="/etc"` -> `400`
4. `a02`: `POST /runs` with `workspace_root="../outside"` -> `400`
5. `a03`: `POST /runs` with non-existent `workspace_root` -> `400`
6. `a04`: `POST /runs` with unknown extra JSON field (`extra="forbid"`) -> `422`
7. `a05`: `POST /runs` with `max_turns=0` (out of bounds `ge=1`) -> `422`
8. `a06`: `POST /runs` with empty `instruction=""` (`min_length=1`) -> `422`
