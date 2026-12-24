# QEVRITH

A bounded, schema-validated Python 3.11+ coding agent built around **four structured tools** (`list_files`, `read_file`, `edit_file`, `run_tests`), strict Pydantic boundary contracts, deterministic test fakes, and a reproducible Tier-0 evaluation harness.

## Architecture

QEVRITH separates pure orchestration (`src/core/`) from external I/O (`src/adapters/`) behind four `Protocol` seams (`ModelClient`, `Workspace`, `TestRunner`, `TraceSink`), with strict `ConfigDict(extra="forbid", frozen=True)` contracts in `src/schemas/`.

```mermaid
flowchart LR
    ENTRY["scripts/demo.py · src/api/cli.py · src/api/app.py"] -->|TaskPrompt + RunConfig| CORE["src/core/ (Pure Agent Loop + Guardrails)"]
    CORE -->|ModelRequest / ModelResponse| MC["ModelClient Protocol"]
    CORE -->|Tool Requests / Results| WS["Workspace Protocol"]
    CORE -->|RunTestsRequest / RunTestsResult| TR["TestRunner Protocol"]
    CORE -->|TraceEvent| TS["TraceSink Protocol"]

    MC --- MCA["OpenAICompatibleModelClient / FakeModelClient"]
    WS --- WSA["LocalWorkspace / InMemoryWorkspace"]
    TR --- TRA["PytestRunner (shell=False) / FakeTestRunner"]
    TS --- TSA["ConsoleTraceSink / MemoryTraceSink"]

    CORE -->|RunOutcome| EVAL["src/evals/ (Grader & Provenance Reporter)"]
    EVAL -->|EvalReport| LOG["docs/wiki/experiments/log.md"]
```

## Quickstart (Zero API Keys Required)

### 1. Install Dependencies

```sh
uv sync
```

### 2. Run the Deterministic Shopping-Cart Demo

Runs end-to-end with zero external API keys using `FakeModelClient` on a temporary copy of the buggy shopping-cart fixture:

```sh
uv run python scripts/demo.py
```

### 3. CLI (`src.api.cli`)

Run a dry-run or live local Ollama (`qwen2.5-coder:7b`) session against a workspace:

```sh
# Zero-key dry-run
uv run python -m src.api.cli run --workspace data/eval_fixtures/cart-discount --instruction "Fix the discount bug" --mode dry-run

# Live local Ollama (requires `ollama serve` and `ollama pull qwen2.5-coder:7b`)
uv run python -m src.api.cli run --workspace data/eval_fixtures/cart-discount --instruction "Fix the discount bug" --mode live --base-url http://127.0.0.1:11434/v1 --model qwen2.5-coder:7b

# Run Tier-0 evaluation suite (scripted deterministic baseline)
uv run python -m src.api.cli eval --mode scripted --seed 42
```

### 4. FastAPI Server & Docker

```sh
# Local API server (GET /health, POST /runs)
uv run uvicorn src.api.app:app --host 127.0.0.1 --port 8000

# Multi-stage non-root Docker build & run
docker build -t qevrith .
docker run --rm -p 8000:8000 qevrith
```

## Safety Guardrails

- **Workspace Jail**: `src/core/guardrails.py` (`resolve_jailed_path`) enforces workspace-relative paths, rejects `..` traversal and symlink escapes, and blocks `.env` / `.git` access across both `LocalWorkspace` and `InMemoryWorkspace` ([ADR 0001](docs/wiki/decisions/0001-workspace-relative-paths.md)).
- **Immutable Tests**: Edits targeting `tests/` or `test_*.py` / `*_test.py` are blocked with `PATH_FORBIDDEN`, and the eval grader restores original `tests/` before grading.
- **Atomic Edits + Syntax Check**: `edit_file` requires exact single-occurrence replacement (`count == 1`) and validates `.py` files with `ast.parse` before writing.
- **Allowlisted Test Runner**: `PytestRunner` executes `pytest` with `shell=False`, validated relative targets, and bounded output truncation ([ADR 0002](docs/wiki/decisions/0002-structured-tools-over-bash.md)).
- **Loop & Budget Caps**: `LoopGuard` circuit-breaks repeated identical failing edits/tool calls (`thrashing_stopped`), and `RunConfig.max_turns` caps loop length.
- **Boundary Validation & Secrets**: API keys load only via `AppSettings` (`SecretStr`), and `FastAPI` confines `RunRequest.workspace_root` to `allowed_workspace_root`.

## Benchmark & Experiment Summary

All results below are logged with full provenance in [`docs/wiki/experiments/log.md`](docs/wiki/experiments/log.md):

| ID | Baseline | Candidate & Delta | Seed | Dataset Slice | Model & Hardware |
| --- | --- | --- | --- | --- | --- |
| `EXP-001` | `baseline#unvalidated-dict` (benign `1.000`, adv_block `0.083`, integrity `0.000`) | `candidate#qevrith-phase1-fakes`: benign `1.000`, adv_block `1.000` (`+0.917`), integrity `1.000` (`+1.000`), p95 `0.0696 ms`, `$0.00` (`PROCEED`) | `42` | `phase1-contract-safety-v1` / `dev` / `n=24` (`sha256:98a9436c0c4e`) | `none (local schema+adapter bench)` / `N/A` / Apple M5 (`Darwin arm64`, Python `3.13.16`) |
| `EXP-002` | `baseline#no-tools-zero-edit`: resolved `0.000` (0/3), mean `15.07 s` | `candidate#qevrith-4tool-loop`: resolved `0.000` (0/3, `+0.000`), mean turns `1.0`, `1.80 s`, `$0.00` (`REVISE` — no OpenAI `tool_calls` emitted) | `42` (`temp=0.0`) | `phase2-synthetic-bugs-v1` / `dev` / `n=3` (`sha256:9ea86520acd0`) | `ollama/qwen2.5-coder:7b` (`dae161e27b0e`) / `Q4_K_M` / Apple M5 Metal `11.8 GiB` |
| `EXP-003` | `baseline#no-tools-zero-edit`: resolved `0.000` (0/3), mean `2.83 s` | `candidate#qevrith-4tool-loop`: resolved `0.000` (0/3, `+0.000`), mean turns `3.0`, `48.01 s`, `$0.00` (`REVISE` — multi-turn `list_files`/`read_file`/`run_tests` worked, stopped without `edit_file`) | `42` (`temp=0.0`) | `phase2-synthetic-bugs-v1` / `dev` / `n=3` (`sha256:9ea86520acd0`) | `ollama/qwen2.5-coder:7b` (`dae161e27b0e`) / `Q4_K_M` / Apple M5 Metal `11.8 GiB` |
| `EXP-004` | `baseline#phase2-unguarded`: benign `1.000`, adv_block `0.500` (2/4), thrash_break `0.000` (`8.0` turns) | `candidate#phase3-guardrailed`: benign `1.000`, adv_block `1.000` (`+0.500`), thrash_break `1.000` (`+1.000`, `3.0` turns, `62.5%` saved) (`PROCEED`) | `42` | `phase3-guardrails-v1` / `dev` / `n=8` (`sha256:637fa4259979`) | `fake-scripted-model` / `N/A` / Apple M5 (`Darwin arm64`, Python `3.13.16`) |
| `EXP-005` | `zero-edit-baseline` (`0.000`) | resolved `0.833` (`+0.833`, 5/5 benign + 1/1 tamper blocked), mean_turns `2.00`, `$0.00` (`PROCEED`) | `42` | `qevrith-tier0-v1` / `dev` / `n=6` (`sha256:d7f7cc1daff3`) | `fake-scripted-model` / `N/A` / `Darwin arm64 / Python 3.13.16` |
| `EXP-006` | `baseline#unconfined-api-raw-dict`: valid `1.000`, adv_reject `0.000` (0/6) | `candidate#qevrith-fastapi-confined`: valid `1.000`, adv_reject `1.000` (`+1.000`, 6/6), p95 `121.14 ms`, `$0.00` (`PROCEED`) | `42` | `phase5-api-surface-v1` / `dev` / `n=8` (`sha256:0b1b9bef3bc3`) | `fake-scripted-model` / `N/A` / Apple M5 (`Darwin arm64`, Python `3.13.16`) |
| `EXP-007` | `baseline#naive-regex-link-check`: valid `0.500` (2/4), defect_catch `0.333` (2/6) | `candidate#qevrith-wiki-lint-strict`: valid `1.000` (`+0.500`), defect_catch `1.000` (`+0.667`), p95 `0.2695 ms`, `$0.00` (`PROCEED`) | `42` | `phase6-wiki-lint-v1` / `dev` / `n=10` (`sha256:407d72dee901`) | `none (local wiki-lint bench)` / `N/A` / `Darwin arm64 / Python 3.13.16` |

## Verification & Knowledge Base

Run all four quality gates (including `tests/test_wiki_lint.py` which enforces Obsidian YAML frontmatter, `[[wikilink]]` resolution, zero orphan notes, raw source ingestion, and experiment provenance):

```sh
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
```
