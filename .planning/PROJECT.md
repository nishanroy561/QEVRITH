# QEVRITH — Minimal, Safe, Evaluated Python Coding Agent

## Vision

Build **QEVRITH**, a minimal, production-disciplined Python coding agent composed of a model, four tools (`list_files`, `read_file`, `edit_file`, `run_tests`), and a bounded, sandboxed loop. Every external dependency sits behind a typed `Protocol` seam (`src/adapters/protocols.py`), every boundary payload is validated by strict Pydantic schemas (`src/schemas/`), and every evaluation metric carries full provenance (`src/evals/`).

## Reference Documents

- [AGENTS.md](../AGENTS.md) — Verification gates, Anti-ML-Slop rules, and Obsidian wiki workflows.
- [docs/wiki/architecture/overview.md](../docs/wiki/architecture/overview.md) — Architecture map, module seams, and domain glossary.
- [docs/wiki/research/qevrith.md](../docs/wiki/research/qevrith.md) — Tiered datasets, baseline papers/libraries, metrics, and failure modes.

## Engineering Constraints

1. **Verification gate**: `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright` (strict), and `uv run pytest` must all exit `0` after any change.
2. **Synthetic fixtures first**: Validate all tools, loop logic, and graders on tiny deterministic `pytest` fixtures in `tests/` before running live LLM APIs or external datasets.
3. **Full metric provenance**: Never report an evaluation metric without baseline comparison, random seed, exact dataset slice (name, split, size/hash), and model + hardware metadata.
4. **Boundary validation & secrets**: Never hardcode API keys (use `src.schemas.AppSettings` with `SecretStr`) and never pass unvalidated `dict` payloads across module seams.

## Out of Scope for v1.0

- Arbitrary unrestricted bash / shell execution (e.g., Terminal-Bench).
- Vector stores, embedding pipelines, or semantic code search.
- Multi-agent swarms or autonomous PR/git-push workflows.
- Hosted web UI beyond the FastAPI/CLI surface.
