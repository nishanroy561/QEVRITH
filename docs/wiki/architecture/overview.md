---
title: Architecture Overview
type: architecture
status: active
created: 2026-12-23
updated: 2026-12-24
tags:
  - architecture
  - overview
  - contracts
  - glossary
sources:
  - docs/raw/building_effectoive_agents.md
  - docs/raw/how_to_use_tools.md
  - docs/raw/how_to_build_an_agent.md
  - docs/raw/mini-swe-agent.md
---

# Architecture Overview

QEVRITH is structured around **deep modules** with small **interfaces** placed at explicit **seams**. Pure orchestration in `src/core/` depends only on strict Pydantic contracts in `src/schemas/` and typed `Protocol` interfaces in `src/adapters/protocols.py`—never on raw `dict` payloads, network clients, or filesystem/subprocess APIs directly.

## Architecture Map

```mermaid
flowchart LR
    API["src/api/ & CLI"] -->|TaskPrompt + RunConfig| CORE["src/core/ (Pure Agent Loop)"]
    CORE -->|ModelRequest / ModelResponse| MC["ModelClient Protocol"]
    CORE -->|Tool Requests / Results| WS["Workspace Protocol"]
    CORE -->|RunTestsRequest / RunTestsResult| TR["TestRunner Protocol"]
    CORE -->|TraceEvent| TS["TraceSink Protocol"]

    MC --- MCA["Adapters: Provider API / FakeModelClient"]
    WS --- WSA["Adapters: Jailed Local FS / InMemoryWorkspace"]
    TR --- TRA["Adapters: Allowlisted pytest / FakeTestRunner"]
    TS --- TSA["Adapters: Console / MemoryTraceSink"]

    CORE -->|RunOutcome| EVAL["src/evals/ (Grader & Report)"]
    EVAL -->|EvalReport + EvalProvenance| EXP["[[experiments/log]]"]
```

## Module Seams & Interfaces

- **`src/schemas/`**: Strict `ConfigDict(extra="forbid", frozen=True)` Pydantic models across four files:
  - `settings.py` — `AppSettings` (`SecretStr` API keys, runtime defaults).
  - `tools.py` — `ToolCall`, `ToolResult`, `ToolErrorCode`, `ToolExecutionError`, and per-tool request/result payloads (`list_files`, `read_file`, `edit_file`, `run_tests`).
  - `agent.py` — `ConversationMessage`, `ModelRequest`, `ModelResponse`, `RunConfig`, `TaskPrompt`, `TraceEvent`, `SafetyMetrics`, `RunOutcome` (including `thrashing_stopped`).
  - `evals.py` — `EvalTask`, `EvalTaskResult`, `SafetyMetrics`, `EvalProvenance`, `EvalReport`.
  - `api.py` — `HealthResponse`, `RunRequest`, `RunResponse`.
- **`src/adapters/protocols.py`**: Four `Protocol` seams where real I/O adapters and deterministic test fakes swap cleanly:
  - `ModelClient` — `complete(ModelRequest) -> ModelResponse`
  - `Workspace` — `list_files`, `read_file`, `edit_file` (enforces workspace jail and `tests/` protection behind the interface)
  - `TestRunner` — `run_tests(RunTestsRequest) -> RunTestsResult` (enforces `shell=False` allowlisted `pytest` and output truncation behind the interface)
  - `TraceSink` — `emit(TraceEvent) -> None`
  - *Fake adapters (`src/adapters/fakes.py`)*: `FakeModelClient`, `InMemoryWorkspace` (full path jail, `.env`/`.git` denylist, `protect_tests_dir`, `count == 1`, and atomic `ast.parse` parity), `FakeTestRunner`, and `MemoryTraceSink`.
  - *Real adapters*: `LocalWorkspace` (`local_workspace.py`), `PytestRunner` (`pytest_runner.py`), `ConsoleTraceSink` (`console_trace.py`), and `OpenAICompatibleModelClient` (`llm_client.py`, supporting local Ollama and OpenAI-compatible servers with fallback JSON/fenced tool-call parsing).
  - *Seam discipline*: Only these four seams are defined because each varies across real execution vs. deterministic tests; speculative seams (embeddings, vector stores, databases) are deferred until concrete implementations exist.
- **`src/core/`**: `loop.py` (`run_agent`), `tools.py` (`DEFAULT_TOOL_SPECS`, `DEFAULT_SYSTEM_PROMPT`), and `guardrails.py` (shared pure path jail, nested `.env`/`.git` denylist, workspace-wide test-file protection, atomic `apply_exact_edit` with line hints + `ast.parse`, `validate_test_target`, and `LoopGuard`), strictly pure orchestration consuming only `src/schemas/` and `src/adapters/protocols.py` (zero direct network, disk, or subprocess calls).
- **`src/evals/`**: Evaluates `RunOutcome` against `EvalTask` (`FAIL_TO_PASS` + `PASS_TO_PASS`) and emits `EvalReport` with full `EvalProvenance`. Includes `fixtures.py` (loading `data/eval_fixtures/`), `grader.py` (restoring immutable `tests/`), `runner.py` (suite runner & CLI), `reporter.py` (Markdown wiki logger), `wiki_lint.py` (Obsidian vault & provenance validator), and phase benchmarks `phase1_bench.py` (`EXP-001`), `phase2_bench.py` (`EXP-002`/`EXP-003`), `phase3_bench.py` (`EXP-004`), `phase5_bench.py` (`EXP-006`), and `phase6_bench.py` (`EXP-007`).
- **`src/api/`**: `app.py` (FastAPI `GET /health` and `POST /runs` with `allowed_workspace_root` confinement) and `cli.py` (`run` and `eval` CLI subcommands), parsing external inputs into `src/schemas/` models.
- **`README.md`, `scripts/demo.py`, `Dockerfile`, `.dockerignore`**: Portfolio documentation with Mermaid architecture & `EXP-001`–`EXP-007` summary, zero-key deterministic shopping-cart demo script, and multi-stage non-root Docker runtime.
- **`configs/`, `data/`, `tests/`**: Static configs, local data (`data/raw/` gitignored), and `pytest` suite starting with deterministic synthetic fixtures.

## Domain Glossary

**Task**:
A bounded coding problem defined by a natural-language instruction and a target **Workspace** with expected test outcomes.
_Avoid_: Prompt, ticket, job.

**Workspace**:
The isolated root directory containing the repository files an agent may inspect and edit during a **Run**.
_Avoid_: Repo, sandbox, folder.

**Tool Call**:
A structured request emitted by the model to invoke one of the four permitted capabilities (`list_files`, `read_file`, `edit_file`, `run_tests`).
_Avoid_: Action, function call, command.

**Tool Result**:
The typed outcome returned to the model after executing a **Tool Call**, carrying either a structured payload or a typed error code.
_Avoid_: Observation, output, response.

**Turn**:
One model inference step plus the execution of any **Tool Call**s requested in that step.
_Avoid_: Iteration, step, round.

**Trace**:
The ordered sequence of observable events recorded across **Turn**s during a **Run**.
_Avoid_: Log, history, transcript.

**Run**:
A single bounded execution of the agent loop on a **Task** up to completion or the turn limit.
_Avoid_: Session, trajectory, execution.

**Resolution**:
The binary grading outcome of a **Task**, achieved only when all target bug tests pass and all regression tests remain passing after the **Run**.
_Avoid_: Pass, score, success.

**Provenance**:
The mandatory four-part record (**Baseline**, random seed, dataset slice, and model/hardware metadata) attached to every reported evaluation metric.
_Avoid_: Metadata, context, config.

## Design Influences

- **Core loop (`src/core/`)**: Keep orchestration simple and inspectable—prefer predefined workflows when tasks are deterministic, and use a linear, grounded [[concepts/react-loop|ReAct Loop]] / [[concepts/minimal-agent-loops|Minimal Agent Loops]] pattern only when open-ended iteration is needed ([[concepts/workflows-vs-agents|Workflows vs. Agents]]).
- **Provider & tool boundaries (`src/adapters/`, `src/schemas/`)**: Validate tool schemas, `tool_choice`, and `tool_result` payloads as Pydantic models and design poka-yoke tool interfaces ([[concepts/tool-use-and-aci|Tool Use and ACI Design]]).
- **Evaluation (`src/evals/`)**: Measure every workflow or agent change against baselines on deterministic fixtures and tracked dataset slices ([[research/qevrith|QEVRITH Coding Agent Research]]).

## Related

- [[index|Wiki Index]]
- [[experiments/log|Experiment Log]]
- [[research/qevrith|QEVRITH Coding Agent Research]]
- [[decisions/0001-workspace-relative-paths|ADR 0001: Workspace-Relative Paths]]
- [[decisions/0002-structured-tools-over-bash|ADR 0002: Four Structured Tools Over Bash]]
