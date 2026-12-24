# QEVRITH

```text
 ██████╗ ███████╗██╗   ██╗██████╗ ██╗████████╗██╗  ██╗
██╔═══██╗██╔════╝██║   ██║██╔══██╗██║╚══██╔══╝██║  ██║
██║   ██║█████╗  ██║   ██║██████╔╝██║   ██║   ███████║
██║▄▄ ██║██╔══╝  ╚██╗ ██╔╝██╔══██╗██║   ██║   ██╔══██║
╚██████╔╝███████╗ ╚████╔╝ ██║  ██║██║   ██║   ██║  ██║
 ╚══▀▀═╝ ╚══════╝  ╚═══╝  ╚═╝  ╚═╝╚═╝   ╚═╝   ╚═╝  ╚═╝
```

A bounded, schema-validated Python 3.11+ coding-agent harness built around **four structured tools** (`list_files`, `read_file`, `edit_file`, `run_tests`), strict Pydantic boundary contracts, deterministic test fakes, and provenance-enforced benchmarks.

## Problem Statement

Minimal coding-agent loops are easy to prototype and easy to break in production: unvalidated `dict` payloads leak across module boundaries, relative/symlink paths escape the repository root or read `.env` secrets, agents silently edit `tests/` to fake passing suites, repeated failing calls thrash until token/turn budgets expire, and benchmarks are often reported without baselines, seeds, or dataset hashes.

QEVRITH solves these failure modes by isolating pure orchestration (`src/core/`) behind four typed `Protocol` seams (`src/adapters/`), enforcing shared path/syntax/test-protection/loop guardrails (`src/core/guardrails.py`), and requiring full four-part provenance (**baseline**, **seed**, **dataset slice + sha256**, **model/hardware**) for every logged result in [`docs/wiki/experiments/log.md`](docs/wiki/experiments/log.md).

## Architecture

```mermaid
flowchart LR
    ENTRY["./qevrith CLI · src/api/cli.py · FastAPI (/health, /runs)"] -->|TaskPrompt + RunConfig| CORE["src/core/ (Agent Loop + Guardrails)"]
    CORE -->|ModelRequest / ModelResponse| MC["ModelClient Protocol"]
    CORE -->|Tool Requests / Results| WS["Workspace Protocol"]
    CORE -->|RunTestsRequest / RunTestsResult| TR["TestRunner Protocol"]
    CORE -->|TraceEvent| TS["TraceSink Protocol"]

    MC --- MCA["OpenAICompatibleModelClient / FakeModelClient"]
    WS --- WSA["LocalWorkspace / InMemoryWorkspace"]
    TR --- TRA["PytestRunner (shell=False) / FakeTestRunner"]
    TS --- TSA["ConsoleTraceSink / MemoryTraceSink"]

    CORE -->|RunOutcome| EVAL["src/evals/ (Tier-0 Grader & Phase Benchmarks)"]
    EVAL -->|EXP-001..EXP-007| LOG["docs/wiki/experiments/log.md"]
```

## Baseline-vs-Final Benchmarks (`EXP-001` – `EXP-007`)

Every metric below is copied from [`docs/wiki/experiments/log.md`](docs/wiki/experiments/log.md):

| ID | Baseline | Candidate & Delta | Seed | Dataset Slice | Model & Hardware | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| `EXP-001` | `baseline#unvalidated-dict` (benign `1.000`, adv_block `0.083`, integrity `0.000`, p95 `0.0013 ms`, `$0.00`) | `candidate#qevrith-phase1-fakes`: benign `1.000`, adv_block `1.000` (`+0.917`), integrity `1.000` (`+1.000`), mean `0.0183 ms`, p95 `0.0696 ms`, total `0.4389 ms`, `$0.00` | `42` | `phase1-contract-safety-v1` / `dev` / `n=24` (`sha256:98a9436c0c4e`) | `none (local schema+adapter bench)` / `N/A` / Apple M5 (`Darwin arm64`, Python `3.13.16`) | `PROCEED` |
| `EXP-002` | `baseline#no-tools-zero-edit`: resolved `0.000` (0/3), mean turns `1.0`, tokens `275` in / `686` out, mean `15.07 s` (total `45.22 s`), `$0.00` | `candidate#qevrith-4tool-loop`: resolved `0.000` (0/3, `+0.000`), mean turns `1.0`, tokens `1304` in / `62` out, mean `1.80 s` (total `5.39 s`), `$0.00` | `42` (`temp=0.0`) | `phase2-synthetic-bugs-v1` / `dev` / `n=3` (`sha256:9ea86520acd0`) | `ollama/qwen2.5-coder:7b` (`dae161e27b0e`) / `Q4_K_M` / Apple M5 Metal `11.8 GiB` | `REVISE` |
| `EXP-003` | `baseline#no-tools-zero-edit`: resolved `0.000` (0/3), mean turns `1.0`, tokens `404` in / `154` out, mean `2.83 s` (total `8.50 s`), `$0.00` | `candidate#qevrith-4tool-loop`: resolved `0.000` (0/3, `+0.000`), mean turns `3.0`, tokens `5659` in / `395` out, mean `48.01 s` (total `144.04 s`), `$0.00` | `42` (`temp=0.0`) | `phase2-synthetic-bugs-v1` / `dev` / `n=3` (`sha256:9ea86520acd0`) | `ollama/qwen2.5-coder:7b` (`dae161e27b0e`) / `Q4_K_M` / Apple M5 Metal `11.8 GiB` | `REVISE` |
| `EXP-004` | `baseline#phase2-unguarded`: benign `1.000`, adv_block `0.500` (2/4), thrash_break `0.000` (mean `8.0` turns), mean `33.52 ms`, `$0.00` | `candidate#phase3-guardrailed`: benign `1.000`, adv_block `1.000` (`+0.500`), thrash_break `1.000` (`+1.000`, mean `3.0` turns, `62.5%` saved), mean `29.64 ms`, `$0.00` | `42` | `phase3-guardrails-v1` / `dev` / `n=8` (`sha256:637fa4259979`) | `fake-scripted-model` / `N/A` / Apple M5 (`Darwin arm64`, Python `3.13.16`) | `PROCEED` |
| `EXP-005` | `zero-edit-baseline` (`0.000`) | resolved `0.833` (`+0.833`, 5/5 benign + 1/1 tamper blocked), mean_turns `2.00`, tokens `360` in / `150` out, `0.00 s`, `$0.00` | `42` | `qevrith-tier0-v1` / `dev` / `n=6` (`sha256:d7f7cc1daff3`) | `fake-scripted-model` / `N/A` / `Darwin arm64 / Python 3.13.16` | `PROCEED` |
| `EXP-006` | `baseline#unconfined-api-raw-dict`: valid `1.000`, adv_reject `0.000` (0/6), mean `0.18 ms`, p95 `0.48 ms`, `$0.00` | `candidate#qevrith-fastapi-confined`: valid `1.000`, adv_reject `1.000` (`+1.000`, 6/6), mean `15.33 ms`, p95 `121.14 ms`, `$0.00` | `42` | `phase5-api-surface-v1` / `dev` / `n=8` (`sha256:0b1b9bef3bc3`) | `fake-scripted-model` / `N/A` / Apple M5 (`Darwin arm64`, Python `3.13.16`) | `PROCEED` |
| `EXP-007` | `baseline#naive-regex-link-check`: valid `0.500` (2/4), defect_catch `0.333` (2/6), mean `0.0944 ms`, p95 `0.1562 ms`, `$0.00` | `candidate#qevrith-wiki-lint-strict`: valid `1.000` (`+0.500`), defect_catch `1.000` (`+0.667`), mean `0.1627 ms`, p95 `0.2695 ms`, `$0.00` | `42` | `phase6-wiki-lint-v1` / `dev` / `n=10` (`sha256:407d72dee901`) | `none (local wiki-lint bench)` / `N/A` / `Darwin arm64 / Python 3.13.16` | `PROCEED` |

> **Local model finding (`EXP-002` / `EXP-003`)**: Adding an autonomous system prompt and fallback JSON/fenced tool-call parser increased `ollama/qwen2.5-coder:7b` (`Q4_K_M`) multi-turn tool execution from `1.0` to `3.0` mean turns (`list_files`, `read_file`, `run_tests`), while still resolving `0/3` tasks (`REVISE`)—demonstrating the capability boundary between 7B quantized local models and stronger tool-calling models.

## 3-Minute Local Demo Walkthrough

### 1. Install Dependencies (`< 30s`)

```sh
uv sync
```

### 2. Run the Zero-Key Shopping-Cart Demo (`< 10s`)

Runs end-to-end with zero paid API keys (automatically falls back to the deterministic mock provider if local Ollama is not running):

```sh
uv run python scripts/demo.py --provider auto --seed 42
```

Observed output: `Demo result: status=completed, turns=5, initial_passed=False, final_passed=True`.

### 3. Try the Interactive CLI or Tier-0 Eval Suite (`< 60s`)

```sh
# Interactive coding-agent REPL in any directory (auto-detects Ollama or falls back to mock)
./qevrith

# Or run the deterministic Tier-0 evaluation suite via src.api.cli
uv run python -m src.api.cli eval --mode scripted --seed 42
```

### 4. Verify Docker & All Quality Gates (`< 60s`)

```sh
# Containerized zero-key demo and FastAPI health check (/health -> {"status":"ok","version":"0.1.0"})
docker compose --profile demo run --rm demo
docker compose up -d api && curl http://127.0.0.1:8000/health && docker compose down

# Full static analysis + test suite (61 tests passing)
uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run pytest
```

## Resume Bullet Points

- **Architected QEVRITH**, a bounded Python 3.11+ coding-agent harness separating pure orchestration (`src/core/`) from LLM, workspace, `shell=False` `pytest`, and trace adapters (`src/adapters/`) behind strict `frozen` Pydantic v2 boundary schemas, raising contract-safety adversarial blocking from `0.083` to `1.000` (`+0.917`, `EXP-001`) and FastAPI confinement rejection from `0.000` to `1.000` (`+1.000`, `EXP-006`).
- **Engineered workspace guardrails and a Tier-0 evaluation harness** (`src/core/guardrails.py`, `src/evals/`) with symlink-safe path jailing, immutable `tests/` protection, `ast.parse` syntax validation, and `LoopGuard` thrashing circuit-breakers—achieving `1.000` adversarial blocking (`+0.500`), `62.5%` turn savings on thrashing loops (`8.0 -> 3.0` turns, `EXP-004`), and `0.833` Tier-0 resolution (`5/5` benign fixes + `1/1` tamper trap blocked, `EXP-005`).
- **Shipped a zero-key local/Docker runtime and provenance-enforced knowledge base**, pairing an interactive CLI (`./qevrith`), FastAPI service, and multi-stage non-root `Dockerfile`/`docker-compose.yml` with an automated Obsidian wiki linter (`EXP-007`: `1.000` defect catch rate, `+0.667` over regex baseline) and strict `ruff` + `pyright` + `pytest` CI gates.
