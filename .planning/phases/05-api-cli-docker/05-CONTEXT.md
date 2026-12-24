# Phase 5 Context — FastAPI / CLI Surface, Docker Packaging & Deterministic Demo

**Phase**: 5 of 6 (`API-01`, `API-02`, `API-03`, `API-04`)
**Date**: 2026-12-24
**Status**: Locked via `gsd-discuss-phase`

## Locked Decisions

1. **FastAPI `/runs` Workspace Confinement (`API-02`)**:
   - `create_app(allowed_workspace_root=..., model_factory=...)` resolves `workspace_root` and rejects any path outside `allowed_workspace_root` or any non-existent directory with HTTP `400`.
   - `model_factory` is injectable so `httpx.ASGITransport` tests run deterministically with zero live API calls.

2. **Zero-Key Deterministic Demo by Default (`API-01`, `API-04`)**:
   - `scripts/demo.py` runs deterministically in `< 2s` with zero API keys (copying `data/eval_fixtures/01_cart_discount` into a `TemporaryDirectory`, printing tool traces, and verifying FAIL -> PASS).
   - Supports an optional `--live` flag to run against local Ollama (`OpenAICompatibleModelClient`).
