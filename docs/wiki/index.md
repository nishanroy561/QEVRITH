---
title: Wiki Index
type: index
status: active
created: 2026-12-23
updated: 2026-12-24
tags:
  - wiki
  - index
sources: []
---

# Wiki Index

Entry point for the LLM-owned project wiki (`docs/wiki/`). Primary sources live untouched in `docs/raw/`.

## Core Pages

- [[architecture/overview|Architecture Overview]] — Module seams, boundary validation contract, and runtime configuration.
- [[experiments/log|Experiment Log]] — Provenance-enforced record of evaluations and training runs (`EXP-001`–`EXP-004`).
- [[log|Wiki Activity Log]] — Chronological log of Ingest, Query, and Lint operations.

## Concepts

- [[concepts/react-loop|ReAct Loop]] — Interleaving reasoning traces with external environment actions.
- [[concepts/workflows-vs-agents|Workflows vs. Agents]] — Anthropic's taxonomy of composable workflows vs. autonomous agents.
- [[concepts/tool-use-and-aci|Tool Use and ACI Design]] — Client/server tools, `tool_choice`, token accounting, and poka-yoke ACI.
- [[concepts/minimal-agent-loops|Minimal Agent Loops]] — Amp's 3-tool Go loop and `mini-swe-agent`'s stateless bash-only design.

## Research

- [[research/qevrith|QEVRITH Coding Agent Research]] — Datasets, baselines, metrics, and failure modes for a 4-tool Python coding agent.

## Directories

- `docs/wiki/decisions/` — Architecture Decision Records (ADRs).
- `docs/raw/` — Immutable primary sources (papers, dataset notes, blog clips).
- `.planning/` — GSD 6-phase `v1.0` milestone roadmap (Phase 3 complete; Phase 4 next).
