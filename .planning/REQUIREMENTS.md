# Requirements — QEVRITH v1.0

## Phase 1: Core Pydantic Schemas, Config, and Mocked Adapters

- **SCH-01**: Strict `ConfigDict(extra="forbid", frozen=True)` Pydantic schemas in `src/schemas/` (`tools.py`, `agent.py`, `evals.py`) covering tool requests/results, conversation messages, run config/outcomes, and provenance-enforced eval reports. *(Done)*
- **SCH-02**: Environment configuration and `SecretStr` API key loading via `src.schemas.AppSettings` (`src/schemas/settings.py`). *(Done)*
- **SCH-03**: Typed `Protocol` seams in `src/adapters/protocols.py` (`ModelClient`, `Workspace`, `TestRunner`, `TraceSink`) plus reusable deterministic in-memory fake adapters in `src/adapters/fakes.py` for unit and integration tests.

## Phase 2: Minimal Working End-to-End Baseline

- **AGT-01**: Pure bounded agent loop in `src/core/` (zero direct network, disk, or subprocess calls) that sends `ModelRequest`, executes requested `ToolCall`s via `Workspace` / `TestRunner`, emits `TraceEvent`s, and terminates on `end_turn` or `max_turns`.
- **AGT-02**: Real local adapters in `src/adapters/` (`LocalWorkspace`, `PytestRunner`, `ConsoleTraceSink`, and an `httpx`-based `ModelClient`).
- **AGT-03**: Observability trace printing/recording every tool call, arguments, and result summary during a run.
- **AGT-04**: End-to-end synthetic bug-fix verification (e.g., shopping-cart discount calculation bug) solved by the loop with a deterministic fake model and verified on a real temporary workspace.

## Phase 3: Core Differentiator — Safety Guardrails, Poka-Yoke ACI & Loop Controls

- **SAF-01**: Workspace path jail using `Path.resolve().is_relative_to(workspace_root.resolve())`, blocking `../` traversal, symlink escapes, `.env`, and `.git/` access with typed `ToolErrorCode` responses.
- **SAF-02**: Read-only `tests/` protection during bug-fix runs (`protect_tests_dir=True`) to prevent Goodhart's Law / test-hacking edits.
- **SAF-03**: Poka-yoke `edit_file` validation: require unique single match (`count == 1`), return actionable `no_match` / `ambiguous_match` errors, and reject invalid Python syntax via `ast.parse` before committing edits.
- **SAF-04**: Safe `run_tests` execution via `subprocess.run(["pytest", ...], shell=False, cwd=workspace_root, timeout=...)` with strict argument allowlisting and head+tail output truncation (`max_test_output_chars`).
- **SAF-05**: Loop thrashing and turn-budget controls (`max_turns` enforcement, repeated-error detection/warnings in trace).

## Phase 4: Automated Evaluation Suite & Reproducible Benchmarks

- **EVL-01**: Tier-0 deterministic synthetic bug-fix suite (5–10 fixtures covering single-file logic bugs, multi-file import/interface bugs, and adversarial path/command/test-tampering traps).
- **EVL-02**: Independent post-run grader in `src/evals/` verifying both `FAIL_TO_PASS` and `PASS_TO_PASS` against an unmodified held-out `tests/` copy.
- **EVL-03**: `EvalReport` generation computing `% Resolved (pass@1)`, edit apply rate, mean turns, token usage, and `SafetyMetrics`, bound to full `EvalProvenance` (baseline, seed, dataset slice, model/hardware metadata).
- **EVL-04**: Automated logging of verified evaluation runs to `docs/wiki/experiments/log.md`.

## Phase 5: FastAPI / CLI Surface, Docker Packaging, and Deterministic Demo

- **API-01**: CLI entrypoint (`qevrith run` / `qevrith eval`) parsing inputs into `src/schemas/` models.
- **API-02**: FastAPI service in `src/api/` exposing `/health` and `/runs` with strict Pydantic request/response contracts.
- **API-03**: Multi-stage `Dockerfile` and `.dockerignore` isolating the runtime environment.
- **API-04**: Zero-API-key deterministic seed/demo script (`scripts/demo.py`) demonstrating the shopping-cart bug fix end-to-end with tool-call traces.

## Phase 6: Documentation, Portfolio Polish, and Final Shipping

- **DOC-01**: Root `README.md` with architecture diagram, quickstart, safety model, and provenance-backed evaluation results.
- **DOC-02**: Architecture Decision Records (ADRs) in `docs/wiki/decisions/` resolving open tensions (relative vs. absolute paths; structured `tool_use` vs. bash-only).
- **DOC-03**: Final `docs/wiki/` Lint pass (zero broken wikilinks, zero orphans, full frontmatter & provenance).
- **DOC-04**: Clean release tag/commit after all four verification gates pass.

## v2 / Deferred

- Tier-1 / Tier-2 external benchmark runners (QuixBugs, Aider Polyglot, SWE-bench Lite Docker harness).
- Multi-provider model routing and prompt/result caching.
- Persistent SQLite trajectory store and web inspector UI.

## Traceability Matrix

| Requirement | Phase | Status |
| --- | --- | --- |
| SCH-01, SCH-02 | Phase 1 | Done |
| SCH-03 | Phase 1 | Done |
| AGT-01 .. AGT-04 | Phase 2 | Pending |
| SAF-01 .. SAF-05 | Phase 3 | Pending |
| EVL-01 .. EVL-04 | Phase 4 | Pending |
| API-01 .. API-04 | Phase 5 | Pending |
| DOC-01 .. DOC-04 | Phase 6 | Pending |
