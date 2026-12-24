# Phase 5 Summary — FastAPI / CLI Surface, Docker Packaging & Deterministic Demo

**Status**: Complete
**Date**: 2026-12-24
**Requirements**: `API-01`, `API-02`, `API-03`, `API-04`

## Delivered

- **API Schemas (`src/schemas/api.py`)**: Strict `HealthResponse`, `RunRequest`, `RunResponse` (`ConfigDict(extra="forbid", frozen=True)`).
- **FastAPI Service (`src/api/app.py`)**: `create_app` exposing `GET /health` and `POST /runs` with `allowed_workspace_root` confinement (HTTP `400` on out-of-root or missing directories) and injectable `model_factory`.
- **CLI (`src/api/cli.py`)**: `run` and `eval` subcommands (`dry-run`, `scripted`, `live`, `--out`, `--log-wiki`).
- **Deterministic Demo (`scripts/demo.py`)**: Zero-key shopping-cart bug-fix demo copying `data/eval_fixtures/01_cart_discount` into a `TemporaryDirectory` (`--live` optional).
- **Docker Packaging (`Dockerfile`, `.dockerignore`)**: Multi-stage `uv` + `python:3.13-slim` build running as non-root `appuser` with `/health` healthcheck.
- **Tests (`tests/test_api_cli.py`)**: 4 tests covering `/health`, `/runs` happy path + `400`/`422` validation, CLI `run`/`eval`, and `scripts/demo.py`.

## Verification

- `uv run ruff check .`: Passed (`0` errors)
- `uv run ruff format --check .`: Passed
- `uv run pyright`: Passed (`0 errors, 0 warnings`)
- `uv run pytest`: Passed (`47 passed`)
- `uv run python scripts/demo.py`: Passed (`status=completed, turns=5, initial_passed=False, final_passed=True`)
