# Phase 6 Context: Documentation, Portfolio Polish, and Final Shipping

**Phase**: 6 (`06-docs-and-shipping`)
**Milestone**: `v1.0`
**Status**: Locked for execution (`/gsd-execute-phase 6`)

## Goal
Complete Qevrith's portfolio-ready documentation, record key architectural decisions as Obsidian ADRs, enforce permanent automated `docs/wiki/` lint checks, and verify clean `v1.0` shipping readiness without modifying core agent runtime behavior.

## Scope & Decisions (Settled from Phases 1–5)
1. **Root `README.md` (`DOC-01`)**:
   - Project overview (Qevrith: bounded Python coding agent with 4 structured tools + safety guardrails).
   - Mermaid architecture diagram showing `src/schemas/`, `src/adapters/`, `src/core/`, `src/evals/`, `src/api/`, and `scripts/demo.py`.
   - Zero-key quickstart: `uv sync`, `uv run python scripts/demo.py`, CLI (`qevrith run` / `qevrith eval`), FastAPI (`uvicorn src.api.app:app`), Docker (`Dockerfile`), and local Ollama (`qwen2.5-coder:7b`) usage.
   - Safety guardrails summary (workspace-relative path confinement, strict allowlisted pytest test runner, max-turn cap, loop detection, `SecretStr` config).
   - Honest benchmark & experiment summary (`EXP-001`–`EXP-006` from `docs/wiki/experiments/log.md`) with full provenance (baseline comparison, seed, dataset slice, model/hardware), explicitly noting local `qwen2.5-coder:7b` (`EXP-002`, `EXP-003`) behavior vs. deterministic/eval baselines.

2. **Obsidian ADRs (`DOC-02`)**:
   - `docs/wiki/decisions/0001-workspace-relative-paths.md`: Rationale for confining all tool file operations (`list_files`, `read_file`, `edit_file`) to workspace-relative paths with symlink/traversal rejection rather than host-absolute paths.
   - `docs/wiki/decisions/0002-structured-tools-over-bash.md`: Rationale for exposing 4 narrow structured tools (`list_files`, `read_file`, `edit_file`, `run_tests`) over an unrestricted shell tool, referencing `docs/raw/how_to_use_tools.md` and `docs/raw/mini-swe-agent.md`.
   - Both ADRs must include the 7-field YAML frontmatter (`title`, `type: decision`, `status: accepted`, `created`, `updated`, `tags`, `sources`) and `[[wikilinks]]`, and be linked from `docs/wiki/index.md` and `docs/wiki/concepts/minimal-agent-loops.md`.

3. **Automated Wiki Lint Gate (`DOC-03`)**:
   - `tests/test_wiki_lint.py` verifying permanently in CI/pytest:
     - Every `.md` note in `docs/wiki/` (excluding `index.md` and `log.md` if applicable, or including all notes with frontmatter) has valid 7-field YAML frontmatter (`title`, `type`, `status`, `created`, `updated`, `tags`, `sources`).
     - Every `[[wikilink]]` (handling escaped `\|` aliases in Markdown tables) resolves to an existing `.md` note in `docs/wiki/`.
     - No orphan `.md` notes in `docs/wiki/` are missing from `docs/wiki/index.md`.
     - No un-ingested `docs/raw/*.md` sources (every non-`README.md` raw file is referenced in at least one `docs/wiki/` note's `sources` or body).
     - Every experiment row in `docs/wiki/experiments/log.md` has all 4 provenance fields populated (baseline, seed, dataset slice, model/hardware).

4. **Wiki Sync & Shipping Readiness (`DOC-04`)**:
   - Update `docs/wiki/index.md`, `docs/wiki/architecture/overview.md`, and `docs/wiki/log.md` with Phase 6 / `v1.0` completion and lint pass.
   - Verify all 4 quality gates (`uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, `uv run pytest`) exit `0`.

## Out of Scope
- Changing runtime behavior in `src/schemas/`, `src/adapters/`, `src/core/`, `src/evals/`, `src/api/`, or `scripts/demo.py`.
- Adding new live LLM API calls or modifying existing `EXP-001`–`EXP-006` results.
