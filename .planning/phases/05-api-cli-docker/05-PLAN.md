# Phase 5 Plan — FastAPI / CLI Surface, Docker Packaging & Deterministic Demo

**Reviewed by**: `gsd-plan-phase` + `plan-eng-review`
**Context**: [05-CONTEXT.md](./05-CONTEXT.md)
**Requirements**: `API-01`, `API-02`, `API-03`, `API-04`

## 1. Exact File Manifest

| Action | File | Purpose |
| --- | --- | --- |
| Modify | `pyproject.toml` | Add `fastapi>=0.115` and `uvicorn>=0.34` to `dependencies` |
| Create | `src/schemas/api.py` | Strict `HealthResponse`, `RunRequest`, `RunResponse` (`ConfigDict(extra="forbid", frozen=True)`) |
| Modify | `src/schemas/__init__.py` | Re-export `HealthResponse`, `RunRequest`, `RunResponse` |
| Create | `src/api/app.py` | `create_app(settings=..., allowed_workspace_root=..., model_factory=...)` with `GET /health` & `POST /runs`, plus `app = create_app()` |
| Create | `src/api/cli.py` | `main(argv=None) -> int` supporting `run` and `eval` subcommands |
| Modify | `src/api/__init__.py` | Export `create_app` |
| Create | `scripts/demo.py` | Deterministic zero-key shopping-cart bug-fix demo (`--live` optional) |
| Create | `Dockerfile` | Multi-stage `uv` + `python:3.13-slim`, non-root user, `/health` healthcheck |
| Create | `.dockerignore` | Exclude `.venv`, `.git`, `.obsidian`, `.env`, caches, `.planning`, `docs/raw` |
| Create | `tests/test_api_cli.py` | FastAPI `ASGITransport` tests, CLI `run`/`eval` tests, and `scripts/demo.py` smoke test |

## 2. Edge Cases & Failure-Mode Matrix

| Case | Trigger | Expected Behavior |
| --- | --- | --- |
| Out-of-root `workspace_root` | `POST /runs` with `/etc` or `../outside` | HTTP `400` (`workspace_root must be inside allowed_workspace_root`) |
| Missing `workspace_root` | `POST /runs` with non-existent subdir | HTTP `400` (`workspace_root does not exist`) |
| Extra/invalid JSON field | `POST /runs` with unknown key | HTTP `422` (`extra="forbid"`) |
| `scripts/demo.py` immutability | Running `scripts/demo.py` repeatedly | Always copies fixture to `TemporaryDirectory`; `data/eval_fixtures/01_cart_discount` untouched |
| Docker secrets/bloat | `docker build` | `.dockerignore` excludes `.env`, `.venv`, `.git`, `.obsidian/`; container runs as non-root user |

## 3. Test Plan (`tests/test_api_cli.py`)

1. `test_health_endpoint`: `GET /health` via `httpx.ASGITransport` returns `200` and `{"status": "ok", ...}`.
2. `test_runs_endpoint_happy_path_and_validation`: `POST /runs` solves `01_cart_discount` copy in `tmp_path`, returns `200` with `RunResponse(status="completed")`; extra field returns `422`; out-of-root or missing directory returns `400`.
3. `test_cli_run_and_eval`: `cli.main(["eval", "--mode", "dry-run", ...])` and `cli.main(["run", ...])` exit `0`.
4. `test_demo_script_runs_deterministically`: `scripts/demo.py` `run_demo(live=False)` completes with `status == "completed"` and `final_passed is True`.

## 4. Verification Gate

```sh
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
uv run python scripts/demo.py
```
