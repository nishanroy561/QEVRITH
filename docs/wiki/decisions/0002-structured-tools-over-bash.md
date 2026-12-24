---
title: ADR 0002 — Four Structured Tools Over Unrestricted Bash
type: decision
status: accepted
created: 2026-12-24
updated: 2026-12-24
tags:
  - decision
  - tools
  - security
  - architecture
sources:
  - docs/raw/how_to_use_tools.md
  - docs/raw/mini-swe-agent.md
  - docs/raw/how_to_build_an_agent.md
---

# ADR 0002 — Four Structured Tools Over Unrestricted Bash

## Context

Ingested sources in [[concepts/minimal-agent-loops|Minimal Agent Loops]] and [[concepts/tool-use-and-aci|Tool Use and ACI Design]] offer two competing agent-computer interfaces:

- `mini-swe-agent` exposes a single unrestricted bash tool via stateless `subprocess.run`, avoiding native tool-calling schemas and relying on container isolation for safety.
- Amp's 3-tool loop and Anthropic's `strict: true` tool-use guidance favor narrow, schema-validated structured tools with explicit poka-yoke guards.

QEVRITH runs both in Docker and directly on local developer machines (e.g., Apple Silicon with local Ollama), where an unrestricted shell tool would allow arbitrary command execution, secret exfiltration, or test-suite tampering.

## Decision

QEVRITH exposes exactly **four structured, Pydantic-validated tools** defined in `src/schemas/tools.py` and `src/core/tools.py`:

1. `list_files` — List workspace-relative files (hiding `.env` and `.git`).
2. `read_file` — Read a workspace-relative file with bounded line ranges.
3. `edit_file` — Perform an atomic exact-string replacement (`count == 1`) with `ast.parse` syntax verification on `.py` files and `tests/` write protection.
4. `run_tests` — Execute allowlisted `pytest` targets via `shell=False` (`PytestRunner` / `FakeTestRunner`) with bounded output truncation.

To support local open-weight models that emit tool calls as plain JSON or fenced code blocks instead of native OpenAI `tool_calls`, `OpenAICompatibleModelClient` (`src/adapters/llm_client.py`) includes a deterministic fallback parser that still validates every parsed call against the strict `ToolCall` Pydantic schema.

## Consequences

- **Positive**: Arbitrary shell commands, network calls, and silent test-file edits are impossible by construction, and every tool call is strictly typed and observable in `TraceEvent`s.
- **Negative**: Smaller local models (`ollama/qwen2.5-coder:7b` in `EXP-002` / `EXP-003`) can struggle to emit valid `edit_file` exact-string replacements compared to stronger tool-calling models.

## Verification

- Guarded structured tools achieved `1.000` adversarial block rate and `62.5%` thrashing turn savings in `EXP-004`, and `0.833` Tier-0 resolution (`5/5` benign + `1/1` tamper blocked) in `EXP-005` ([[experiments/log|Experiment Log]]).
- Fallback JSON/fenced parsing in `EXP-003` increased `ollama/qwen2.5-coder:7b` multi-turn tool execution from `1.0` to `3.0` mean turns (`0/3` resolved, `REVISE`).

## Related

- [[architecture/overview|Architecture Overview]]
- [[concepts/minimal-agent-loops|Minimal Agent Loops]]
- [[concepts/tool-use-and-aci|Tool Use and ACI Design]]
- [[experiments/log|Experiment Log]]
- [[index|Wiki Index]]
