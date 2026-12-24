---
title: ADR 0001 — Workspace-Relative Paths Over Host-Absolute Paths
type: decision
status: accepted
created: 2026-12-24
updated: 2026-12-24
tags:
  - decision
  - security
  - aci
  - guardrails
sources:
  - docs/raw/how_to_build_an_agent.md
  - docs/raw/how_to_use_tools.md
---

# ADR 0001 — Workspace-Relative Paths Over Host-Absolute Paths

## Context

Ingested sources in [[concepts/minimal-agent-loops|Minimal Agent Loops]] and [[concepts/tool-use-and-aci|Tool Use and ACI Design]] present a tension on file paths:

- *How to Build an Agent* (Amp) uses workspace-relative paths (`read_file`, `list_files`, `edit_file`) because the client owns the workspace root.
- Anthropic's SWE-bench poka-yoke guidance recommends requiring absolute paths so the model does not drift across changing working directories.

In QEVRITH, the agent operates inside a single bounded **Workspace** per **Run**, while host paths outside the workspace must remain completely inaccessible (including via FastAPI `POST /runs` or symlinks).

## Decision

All QEVRITH file-tool schemas (`list_files`, `read_file`, `edit_file`) accept **workspace-relative paths** (defaulting `list_files` to `.`) and reject host-absolute paths, `..` parent traversal, symlink escapes, `.env` / `.git` segments, and `tests/` edits inside `src/core/guardrails.py` (`resolve_jailed_path`).

- `LocalWorkspace` (`src/adapters/local_workspace.py`) and `InMemoryWorkspace` (`src/adapters/fakes.py`) share identical validation semantics so unit tests faithfully mirror production filesystem behavior.
- At the HTTP boundary (`src/api/app.py`), `allowed_workspace_root` confines every incoming `RunRequest.workspace_root` to an explicit server-configured root directory.

## Consequences

- **Positive**: Zero `cwd` drift (stateless calls always resolve against `RunConfig.workspace_root`), no host filesystem layout leakage in prompts, and 100% parity between `InMemoryWorkspace` and `LocalWorkspace`.
- **Negative**: Models accustomed to emitting `/workspace/...` or host-absolute paths receive a typed `PATH_OUTSIDE_WORKSPACE` error and must retry with a relative path.

## Verification

- Proven in `EXP-001` (`candidate#qevrith-phase1-fakes`: `1.000` adversarial block rate vs. `0.083` unvalidated baseline, `+0.917`) and `EXP-004` (`candidate#phase3-guardrailed`: `1.000` adversarial block rate on symlink and test-tampering traps), recorded in [[experiments/log|Experiment Log]].

## Related

- [[architecture/overview|Architecture Overview]]
- [[concepts/minimal-agent-loops|Minimal Agent Loops]]
- [[concepts/tool-use-and-aci|Tool Use and ACI Design]]
- [[experiments/log|Experiment Log]]
- [[index|Wiki Index]]
