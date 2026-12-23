---
title: Architecture Overview
type: architecture
status: active
created: 2026-12-23
updated: 2026-12-23
tags:
  - architecture
  - overview
sources: []
---

# Architecture Overview

## Module Seams

- `src/schemas/` — Pydantic domain models and `AppSettings` (`src/schemas/settings.py`). All external data is validated here before entering internal modules.
- `src/adapters/` — External I/O boundaries (LLM providers, storage, HTTP clients).
- `src/core/` — Pure domain logic, pipelines, and orchestration operating on typed schemas.
- `src/evals/` — Deterministic evaluation harnesses, scorers, and benchmark runners.
- `src/api/` — Service endpoints and request/response boundary handlers.
- `configs/` — Static configuration files.
- `data/` — Local data artifacts (`data/raw/` is gitignored).
- `tests/` — Pytest suite starting with deterministic synthetic fixtures.

## Boundary Contract

- Load environment configuration and secrets via `src.schemas.AppSettings` (`SecretStr`).
- Pass typed Pydantic models—not raw `dict` payloads—between `adapters`, `core`, `evals`, and `api`.

## Related

- [[index|Wiki Index]]
- [[experiments/log|Experiment Log]]
