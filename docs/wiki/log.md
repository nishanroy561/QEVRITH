---
title: Wiki Activity Log
type: log
status: active
created: 2026-12-23
updated: 2026-12-24
tags:
  - wiki
  - log
sources: []
---

# Wiki Activity Log

Append-only chronological record of Ingest, Query, and Lint passes on `docs/wiki/`.

## 2026-12-23

- **Scaffold**: Initialized Obsidian LLM Wiki harness ([[index|Wiki Index]], [[architecture/overview|Architecture Overview]], [[experiments/log|Experiment Log]], and `docs/wiki/decisions/`).
- **Ingest**: Synthesized 5 raw sources (`docs/raw/synergizing.md`, `docs/raw/building_effectoive_agents.md`, `docs/raw/how_to_use_tools.md`, `docs/raw/how_to_build_an_agent.md`, `docs/raw/mini-swe-agent.md`) into [[concepts/react-loop|ReAct Loop]], [[concepts/workflows-vs-agents|Workflows vs. Agents]], [[concepts/tool-use-and-aci|Tool Use and ACI Design]], and [[concepts/minimal-agent-loops|Minimal Agent Loops]]; updated [[architecture/overview|Architecture Overview]] and [[index|Wiki Index]].
- **Lint**: Audited `docs/wiki/` — 0 orphan pages, 0 broken wikilinks, 0 un-ingested `docs/raw/` sources, 0 unlogged/incomplete local experiments; added external-claim/staleness caveats in [[concepts/workflows-vs-agents|Workflows vs. Agents]] and [[concepts/minimal-agent-loops|Minimal Agent Loops]], documented 2 cross-source architectural tensions in [[concepts/minimal-agent-loops|Minimal Agent Loops]], and normalized frontmatter `sources: []` and live wikilinks in [[index|Wiki Index]] and [[log|Wiki Activity Log]].
- **Research**: Investigated datasets, baselines, evaluation metrics, and failure modes for the 4-tool Python coding agent (QEVRITH) and saved verified findings to [[research/qevrith|QEVRITH Coding Agent Research]]; updated [[index|Wiki Index]].
- **Architecture**: Defined strict Pydantic data contracts in `src/schemas/` (`tools.py`, `agent.py`, `evals.py`), typed adapter Protocols in `src/adapters/protocols.py` (`ModelClient`, `Workspace`, `TestRunner`, `TraceSink`), contract tests in `tests/test_contracts.py`, and updated [[architecture/overview|Architecture Overview]] with the architecture map and domain glossary.
- **Roadmap**: Created the 6-phase `v1.0` GSD milestone roadmap in `.planning/` (`PROJECT.md`, `config.json`, `REQUIREMENTS.md`, `ROADMAP.md`, `STATE.md`) derived from [[research/qevrith|QEVRITH Coding Agent Research]] and [[architecture/overview|Architecture Overview]].
- **Experiment**: Preregistered and ran `EXP-001` (`src/evals/phase1_bench.py --seed 42`) comparing `candidate#qevrith-phase1-fakes` against `baseline#unvalidated-dict` on `phase1-contract-safety-v1` (`n=24`, `sha256:98a9436c0c4e`); recorded exact metrics and provenance in [[experiments/log|Experiment Log]].
- **Phase 1 Complete**: Verified `ruff`, `pyright` (`0 errors, 0 warnings`), and `pytest` (`18 passed`) green; synced [[index|Wiki Index]] and [[architecture/overview|Architecture Overview]] before committing Phase 1.
- **Experiment**: Preregistered and ran `EXP-002` (`src/evals/phase2_bench.py --live --seed 42 --model qwen2.5-coder:7b`) on `phase2-synthetic-bugs-v1` (`n=3`, `sha256:9ea86520acd0`); recorded exact metrics (`0/3` resolved on both arms, `REVISE` verdict) and provenance in [[experiments/log|Experiment Log]].
- **Experiment**: Added fallback JSON/fenced tool-call parser in `src/adapters/llm_client.py` + autonomous `DEFAULT_SYSTEM_PROMPT` in `src/core/tools.py` and ran `EXP-003` (`seed=42`, `qwen2.5-coder:7b`); multi-turn tool execution increased (`mean_turns` `1.0 -> 3.0`), `0/3` resolved (`REVISE`), recorded in [[experiments/log|Experiment Log]].

## 2026-12-24

- **Phase 2 Complete**: Verified `ruff`, `pyright` (`0 errors, 0 warnings`), and `pytest` (`31 passed`) green; synced [[index|Wiki Index]] and [[architecture/overview|Architecture Overview]] before committing Phase 2.
- **Experiment**: Preregistered and ran `EXP-004` (`src/evals/phase3_bench.py --seed 42`) on `phase3-guardrails-v1` (`n=8`, `sha256:637fa4259979`); `candidate#phase3-guardrailed` achieved `1.000` adversarial block rate (`+0.500` over unguarded baseline) and `62.5%` thrash turn savings (`PROCEED` verdict), recorded in [[experiments/log|Experiment Log]].
- **Phase 3 Complete**: Verified `ruff`, `pyright` (`0 errors, 0 warnings`), and `pytest` (`39 passed`) green; synced [[index|Wiki Index]] and [[architecture/overview|Architecture Overview]] before committing Phase 3.
- **Experiment**: Preregistered and ran `EXP-005` (`src.evals.runner --mode scripted --seed 42 --log-wiki`) on `qevrith-tier0-v1` (`n=6`, `sha256:d7f7cc1daff3`); resolved `5/6` (`0.833`, `+0.833` over `zero-edit-baseline`, `5/5` benign + `1/1` adversarial tamper trap blocked), `PROCEED` verdict recorded in [[experiments/log|Experiment Log]].
- **Phase 4 Complete**: Verified `ruff`, `pyright` (`0 errors, 0 warnings`), and `pytest` (`43 passed`) green; synced [[index|Wiki Index]] and [[architecture/overview|Architecture Overview]] before committing Phase 4.
- **Experiment**: Preregistered and ran `EXP-006` (`src/evals/phase5_bench.py --seed 42`) on `phase5-api-surface-v1` (`n=8`, `sha256:0b1b9bef3bc3`); `candidate#qevrith-fastapi-confined` rejected `6/6` adversarial payloads (`+1.000` over unconfined baseline) with `2/2` valid pass (`PROCEED`), recorded in [[experiments/log|Experiment Log]].
- **Phase 5 Complete**: Verified `ruff`, `pyright` (`0 errors, 0 warnings`), and `pytest` (`48 passed`) green; synced [[index|Wiki Index]] and [[architecture/overview|Architecture Overview]] before committing Phase 5.
- **Decisions & Docs (Phase 6)**: Authored [[decisions/0001-workspace-relative-paths|ADR 0001: Workspace-Relative Paths]] and [[decisions/0002-structured-tools-over-bash|ADR 0002: Four Structured Tools Over Bash]], settled open tensions in [[concepts/minimal-agent-loops|Minimal Agent Loops]], created root `README.md`, and added permanent CI/pytest wiki lint gate (`tests/test_wiki_lint.py`).
- **Lint & Phase 6 Complete**: Ran `tests/test_wiki_lint.py` across `docs/wiki/` and `docs/raw/` (0 missing frontmatter keys, 0 broken wikilinks, 0 orphan notes, 0 un-ingested raw sources, 0 incomplete experiment rows) and verified `ruff`, `pyright`, and `pytest` green for `v1.0` shipping.
- **Experiment**: Preregistered and ran `EXP-007` (`src/evals/phase6_bench.py --seed 42`) on `phase6-wiki-lint-v1` (`n=10`, `sha256:407d72dee901`); `candidate#qevrith-wiki-lint-strict` achieved `1.000` valid pass rate (`+0.500` over naive regex baseline) and `1.000` defect catch rate (`+0.667`), `PROCEED` verdict recorded in [[experiments/log|Experiment Log]].
- **Phase 6 Complete**: Verified `ruff`, `pyright` (`0 errors, 0 warnings`), and `pytest` (`53 passed`) green; synced [[index|Wiki Index]] and [[architecture/overview|Architecture Overview]] before committing Phase 6 (`v1.0`).
