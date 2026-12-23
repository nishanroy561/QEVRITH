---
title: Wiki Activity Log
type: log
status: active
created: 2026-12-23
updated: 2026-12-23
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
