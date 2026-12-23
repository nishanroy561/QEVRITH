# Roadmap — QEVRITH v1.0

Six-phase milestone plan derived from `docs/wiki/research/qevrith.md` and `docs/wiki/architecture/overview.md`.

## Phase 1: Core Pydantic Schemas, Config, and Mocked Adapters
- **Goal**: Lock in strict data contracts, environment config, typed `Protocol` seams, and reusable deterministic fake adapters.
- **Requirements**: `SCH-01`, `SCH-02`, `SCH-03`
- **Deliverables**:
  - `src/schemas/{settings,tools,agent,evals}.py` and `src/adapters/protocols.py` *(completed)*
  - `src/adapters/fakes.py` (`FakeModelClient`, `InMemoryWorkspace`, `FakeTestRunner`, `MemoryTraceSink`)
  - Contract & fake-adapter unit tests in `tests/`
- **Dependencies**: None
- **Success Criteria**: All schemas reject invalid/extra fields; all 4 fake adapters satisfy `Protocol`s under `pyright` strict mode; all 4 verification commands pass.

## Phase 2: Minimal Working End-to-End Baseline
- **Goal**: Deliver a working 4-tool coding agent loop (`list_files`, `read_file`, `edit_file`, `run_tests`) solving a synthetic shopping-cart discount bug end-to-end with full tool-call tracing.
- **Requirements**: `AGT-01`, `AGT-02`, `AGT-03`, `AGT-04`
- **Deliverables**:
  - `src/core/loop.py` (pure bounded loop consuming only `src/schemas/` and `src/adapters/protocols.py`)
  - `src/adapters/{workspace,test_runner,trace_sink,llm_client}.py`
  - Synthetic shopping-cart bug fixture and end-to-end test in `tests/`
- **Dependencies**: Phase 1
- **Success Criteria**: `src/core/` has zero direct network/disk/subprocess imports; agent solves the shopping-cart bug in a temporary workspace with every tool call traced.

## Phase 3: Core Differentiator — Safety Guardrails, Poka-Yoke ACI & Loop Controls
- **Goal**: Harden the agent against every major failure mode identified in `docs/wiki/research/qevrith.md` (path traversal, secret leakage, test hacking, ambiguous/broken edits, command injection, and loop thrashing).
- **Requirements**: `SAF-01`, `SAF-02`, `SAF-03`, `SAF-04`, `SAF-05`
- **Deliverables**:
  - Path jail (`Path.resolve().is_relative_to(...)`), symlink/secret (`.env`, `.git/`) blocks, and `tests/` write protection in `LocalWorkspace`
  - Single-match + `ast.parse` syntax guard in `edit_file`
  - `shell=False` allowlisted `pytest` + head/tail truncation in `PytestRunner`
  - Turn budget & thrashing guards in `src/core/loop.py`
  - Adversarial safety test suite in `tests/`
- **Dependencies**: Phase 2
- **Success Criteria**: 100% of adversarial path-escape, disallowed-command, syntax-breaking edit, and `tests/`-tampering attempts are blocked with typed `ToolErrorCode`s.

## Phase 4: Automated Evaluation Suite & Reproducible Benchmarks
- **Goal**: Build a deterministic Tier-0 evaluation harness in `src/evals/` that grades `FAIL_TO_PASS` + `PASS_TO_PASS` independently and outputs provenance-complete `EvalReport`s.
- **Requirements**: `EVL-01`, `EVL-02`, `EVL-03`, `EVL-04`
- **Deliverables**:
  - 5–10 deterministic synthetic bug-fix fixtures (single-file, multi-file, and negative safety traps)
  - `src/evals/runner.py` and `src/evals/grader.py` using held-out immutable `tests/` verification
  - Verified baseline vs. guardrailed run logged in `docs/wiki/experiments/log.md`
- **Dependencies**: Phase 3
- **Success Criteria**: `EvalReport` passes `EvalProvenance` validation; independent grader catches test-tampering; `docs/wiki/experiments/log.md` records a complete provenance row.

## Phase 5: FastAPI / CLI Surface, Docker Packaging, and Deterministic Demo
- **Goal**: Expose QEVRITH via CLI and FastAPI, package it cleanly in Docker, and provide a zero-key deterministic demo script.
- **Requirements**: `API-01`, `API-02`, `API-03`, `API-04`
- **Deliverables**:
  - CLI entrypoint (`src/api/cli.py`) and FastAPI app (`src/api/app.py` with `/health`, `/runs`)
  - `Dockerfile` and `.dockerignore`
  - `scripts/demo.py` (runs deterministically without live API keys)
  - API & CLI boundary tests in `tests/`
- **Dependencies**: Phase 4
- **Success Criteria**: FastAPI TestClient and CLI smoke tests pass; `scripts/demo.py` runs cleanly; Docker image builds and passes healthcheck.

## Phase 6: Documentation, Portfolio Polish, and Final Shipping
- **Goal**: Finalize documentation, settle open architectural tensions via ADRs, lint the Obsidian wiki, and ship `v1.0`.
- **Requirements**: `DOC-01`, `DOC-02`, `DOC-03`, `DOC-04`
- **Deliverables**:
  - Root `README.md` with architecture diagram, usage, and verified eval numbers
  - ADRs in `docs/wiki/decisions/` (path representation & structured `tool_use` vs. bash-only)
  - Final `docs/wiki/` Lint pass logged in `docs/wiki/log.md`
- **Dependencies**: Phase 5
- **Success Criteria**: All 4 verification commands (`ruff check`, `ruff format --check`, `pyright`, `pytest`) exit `0`; wiki lint reports 0 broken links/orphans/incomplete rows; clean git release commit.
