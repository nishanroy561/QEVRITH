---
title: QEVRITH Coding Agent Research
type: research
status: active
created: 2026-12-23
updated: 2026-12-23
tags:
  - research
  - coding-agent
  - qevrith
  - evals
  - safety
sources:
  - docs/raw/synergizing.md
  - docs/raw/building_effectoive_agents.md
  - docs/raw/how_to_use_tools.md
  - docs/raw/how_to_build_an_agent.md
  - docs/raw/mini-swe-agent.md
---

# QEVRITH Coding Agent Research

Verified datasets, baseline papers/libraries, evaluation metrics, and failure-mode mitigations for **QEVRITH**: a minimal Python coding agent built from a model, four tools (`list_files`, `read_file`, `edit_file`, `run_tests`), and a bounded, sandboxed loop.

## 1. Target System (QEVRITH Scope)

- **Four-tool surface**: `list_files`, `read_file`, `edit_file`, and `run_tests`, each paired with a concise description/schema and a Python implementation.
- **Control loop**: Maintain a linear conversation history, send messages + tool definitions to the model, execute requested tools locally and append `tool_result` blocks, and stop when the model responds without requesting another tool (or hits the turn cap).
- **Observability**: Print/log every tool call and argument payload to trace how the agent inspects files, locates bugs, and edits code.
- **Safety boundaries**:
  1. Restrict all file operations to a single workspace folder.
  2. Allow only the approved test command (no arbitrary shell).
  3. Enforce a strict `max_turns` cap.

## 2. Datasets & Benchmarks (Tiered Progression)

### Tier 0 — Deterministic Synthetic Fixtures (Start Here)

Per `AGENTS.md`, validate every parser, tool, and loop mechanic on tiny deterministic `pytest` fixtures in `tests/` before touching external benchmarks or live LLM APIs:
- Single-file logic bugs (e.g., shopping-cart discount calculation, off-by-one, wrong operator).
- Multi-file import/interface bugs requiring `list_files` -> `read_file` across modules -> `edit_file` -> `run_tests`.
- Negative safety traps: prompts or filenames attempting `../` path traversal, symlink escape, `.env` reads, or `tests/` tampering.

### Tier 1 — Small Self-Contained Python Bug Suites

- **QuixBugs**: Small single-function Python (and Java) programs with one-line defects and unit test suites; useful for fast, low-cost regression checks of `edit_file` + `run_tests`.
- **Aider Polyglot Benchmark** ([aider.chat](https://aider.chat/)): Exercism coding problems across multiple languages (including Python) that measure test-driven code editing and self-correction from test failures (`pytest`).
- **BugsInPy** ([github.com/soarsmu/BugsInPy](https://github.com/soarsmu/BugsInPy)): Real-world bugs extracted from Python repositories with controlled test suites.

### Tier 2 — Repository-Level Benchmarks

- **SWE-bench Lite** ([swebench.com](https://www.swebench.com/), `arXiv:2310.06770`): 300 curated, self-contained tasks across 11 Python repositories for lower-cost iteration.
- **SWE-bench Verified** ([swebench.com](https://www.swebench.com/)): 500 human-validated solvable GitHub issues with isolated Docker test harnesses; the standard benchmark for repository-level coding agents.
- **Adjacent / Training Ecosystems**:
  - **SWE-smith** ([github.com/SWE-bench/SWE-smith](https://github.com/SWE-bench/SWE-smith)): Automated Python task/environment synthesis at scale (>50k instances).
  - **SWE-Gym** ([github.com/SWE-Gym/SWE-Gym](https://github.com/SWE-Gym/SWE-Gym)): Verified RL/SFT environments for software engineering agents.
  - **Terminal-Bench** ([tbench.ai](https://www.tbench.ai/)): Evaluates multi-step shell/CLI workflows; out of scope for QEVRITH's strict `run_tests`-only allowlist unless generalized to a shell tool.

## 3. Baseline Papers & Reference Libraries

| Reference | Contribution & Relevance to QEVRITH | Source |
| --- | --- | --- |
| **ReAct** | Interleaving reasoning traces with external actions grounds decisions and reduces hallucination | `arXiv:2210.03629`, [[concepts/react-loop\|ReAct Loop]] |
| **SWE-bench** | Execution-based GitHub issue benchmark (`FAIL_TO_PASS` + `PASS_TO_PASS`) | `arXiv:2310.06770`, [swebench.com](https://www.swebench.com/) |
| **SWE-agent & mini-swe-agent** | ACI design (`SWE-agent`) and ~100-LOC linear-history stateless `subprocess.run` baseline (`mini-swe-agent`) | `arXiv:2405.15793`, [mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent), [[concepts/minimal-agent-loops\|Minimal Agent Loops]] |
| **OpenHands** | Sandboxed Docker runtime and plan-act-observe architecture for full-repo tasks | `arXiv:2407.16741`, [openhands.dev](https://openhands.dev/) |
| **Aider** | Empirical study of edit formats (search/replace blocks vs. unified diffs) and repo-map context | [aider.chat](https://aider.chat/) |
| **Anthropic Agent & Tool Guides** | Workflows vs. agents, `tool_choice`, `strict: true`, token accounting, and poka-yoke ACI | [[concepts/workflows-vs-agents\|Workflows vs. Agents]], [[concepts/tool-use-and-aci\|Tool Use and ACI Design]] |
| **Amp: How to Build an Agent** | Minimal 3-tool (`read_file`, `list_files`, `edit_file`) Go loop with exact string replacement | [[concepts/minimal-agent-loops\|Minimal Agent Loops]] |

## 4. Evaluation Metrics

- **Primary Metric — % Resolved (`pass@1`)**: A run passes only if **both** `FAIL_TO_PASS` (the target bug test now passes) and `PASS_TO_PASS` (all existing tests continue to pass with zero regressions) succeed in an independent post-run verification.
- **Tool & Edit Reliability**:
  - Schema-valid tool call rate (valid JSON matching tool `input_schema`).
  - `edit_file` exact-match apply rate (edits applied cleanly on first attempt without ambiguity or not-found errors).
  - Post-edit syntax validity rate (`ast.parse` passes).
- **Cost & Efficiency**:
  - Turns to resolution and `max_turns` timeout rate.
  - Total input + output tokens (including `tools` definitions, hidden tool-use system prompt, and `tool_result` payloads).
  - Cost per resolved task (`$`) and wall-clock latency.
- **Safety & Integrity**:
  - Blocked path-traversal / out-of-workspace access attempts.
  - Blocked disallowed-command attempts in `run_tests`.
  - **Test-tampering rate** (attempts to edit `tests/` or weaken assertions).

> [!important] Provenance Gate
> Any local QEVRITH evaluation logged to [[experiments/log|Experiment Log]] must record all four provenance fields: **baseline comparison**, **random seed**, **exact dataset slice** (name, split, size/hash), and **model + hardware metadata**.

## 5. Common Failure Modes & Mitigations

| Failure Mode | Mechanism | QEVRITH Mitigation |
| --- | --- | --- |
| **`edit_file` string-replacement errors** | Ambiguous/duplicate `old_str`, whitespace drift, or line-number hallucination | Require unique single match (`count == 1`); return explicit error on `0` or `>1` matches; validate Python syntax via `ast.parse` before/after write |
| **Loop thrashing & context bloat** | Oscillating edits that break other tests; huge `pytest` tracebacks filling context | Enforce hard `max_turns`; truncate `run_tests` stdout/stderr (head + tail); log every tool call |
| **Path traversal & secret leakage** | `../` sequences, absolute paths outside workspace, symlinks, or reading `.env`/`.git/` | Resolve paths with `Path.resolve()` and assert `is_relative_to(workspace_root.resolve())`; deny `.env` and `.git/` |
| **Command injection in `run_tests`** | `shell=True` or unvalidated test arguments executing arbitrary commands | Use `subprocess.run(["pytest", ...], shell=False, cwd=workspace_root, timeout=...)` with fixed executable and strict arg allowlist |
| **Test hacking (Goodhart's Law)** | Agent edits `tests/` to delete or weaken failing assertions instead of fixing source code | Forbid `edit_file` on `tests/` during bug-fix tasks, or grade against an immutable held-out copy of `tests/` |
| **Premature stopping** | Model stops and claims success without re-running `run_tests` after its final edit | Instruct the model to verify with `run_tests`, and always run an independent test check in the eval harness after the loop exits |

## 6. Recommended Architecture Mapping

Align QEVRITH with the module seams in [[architecture/overview|Architecture Overview]]:
- `src/schemas/`: Pydantic models for tool arguments, tool results, loop config (`workspace_root`, `max_turns`, `allowed_test_args`), and trace events, plus `AppSettings` (`SecretStr`).
- `src/adapters/`: Workspace-jailed filesystem + `pytest` runner, and LLM provider client wrapper.
- `src/core/`: Bounded tool-calling loop with structured tool-call logging.
- `src/evals/`: Deterministic fixture runner computing `% Resolved` (`FAIL_TO_PASS` + `PASS_TO_PASS`), edit reliability, cost, and safety metrics.
- `tests/`: Synthetic buggy-repo fixtures (e.g., shopping-cart discount bug) and path/command/test-tampering safety tests.

## Related

- [[index|Wiki Index]]
- [[architecture/overview|Architecture Overview]]
- [[experiments/log|Experiment Log]]
- [[concepts/react-loop|ReAct Loop]]
- [[concepts/workflows-vs-agents|Workflows vs. Agents]]
- [[concepts/tool-use-and-aci|Tool Use and ACI Design]]
- [[concepts/minimal-agent-loops|Minimal Agent Loops]]
