---
title: Minimal Agent Loops
type: concept
status: active
created: 2026-12-23
updated: 2026-12-24
tags:
  - agents
  - architecture
  - minimalism
sources:
  - docs/raw/how_to_build_an_agent.md
  - docs/raw/mini-swe-agent.md
---

# Minimal Agent Loops

Both *How to Build an Agent* (Amp / Thorsten Ball) and *mini-swe-agent* (Princeton & Stanford SWE-agent team) demonstrate that effective coding agents reduce to a tight LLM + environment feedback loop without complex frameworks.

## Amp's 3-Tool Code-Editing Agent (~300–400 LOC Go)

- **Stateless API, client-owned history**: The server holds no state; the client maintains the growing `conversation` slice and sends it on every turn.
- **Inner loop**: Read user input -> call inference -> inspect response blocks. If any `tool_use` blocks appear, execute each locally, append `tool_result` blocks as a user message, and loop back to inference **without** waiting for user input. Only prompt the user again when the model emits no tool calls.
- **Three-tool surface**:
  - `read_file`: Read file contents at a relative path.
  - `list_files`: Walk directory contents (marking directories with a trailing `/`).
  - `edit_file`: Exact string replacement (`old_str` -> `new_str`), creating the file when `old_str == ""` and the file does not exist.

## mini-swe-agent (~100 LOC Python)

- **Radical minimalism**: ~100 lines for the core agent class, with a README-reported score of >74% on SWE-bench Verified (external figure, not locally reproduced with seed/slice/model/hardware provenance).
- **Bash-only interface**: Uses no native tool-calling API or custom file-editing tools—only bash commands. This works with any model and requires zero extra packages inside target containers.
- **Stateless `subprocess.run` per action**: Avoids persistent stateful shell sessions. Every command runs independently, making Docker, Podman, Singularity, or Bubblewrap sandboxing a drop-in swap for `subprocess.run`.
- **Strictly linear history**: Every step appends directly to the message list, so the trajectory and the LM prompt are identical—simplifying debugging, fine-tuning, and RL without overfitting to a heavy scaffold.

## Comparison

| Dimension | Amp 3-Tool Agent | mini-swe-agent |
| --- | --- | --- |
| **Tool Interface** | Structured `tool_use` (`read_file`, `list_files`, `edit_file`) | Bash-only (no native tool-calling schema required) |
| **Shell / Execution State** | In-process Go file/dir calls | Stateless `subprocess.run` per step |
| **History Model** | Client-maintained `conversation` slice with `tool_use` / `tool_result` | Strictly linear message list (trajectory == prompt) |
| **Sandboxing** | Local working directory | Drop-in swap to Docker, Podman, Singularity, Bubblewrap |
| **Best Fit** | Interactive terminal coding assistant | Benchmarks, local CLI, FT/RL without scaffold overfitting |

## Open Tensions

Design contradictions across ingested sources, now settled in `docs/wiki/decisions/`:

- **Relative vs. absolute filepaths**: Amp's `read_file` and `list_files` accept relative paths, whereas [[concepts/tool-use-and-aci|Tool Use and ACI Design]] (Anthropic's SWE-bench poka-yoke finding) recommends always requiring absolute paths to prevent `cwd` drift. **Settled** by [[decisions/0001-workspace-relative-paths|ADR 0001: Workspace-Relative Paths]] (workspace-relative paths + strict jail).
- **Structured `tool_use` schemas vs. bash-only**: [[concepts/tool-use-and-aci|Tool Use and ACI Design]] and [[architecture/overview|Architecture Overview]] favor typed Pydantic tool schemas (`strict: true`), whereas `mini-swe-agent` avoids native tool calling altogether in favor of bash-only stateless `subprocess.run`. **Settled** by [[decisions/0002-structured-tools-over-bash|ADR 0002: Four Structured Tools Over Bash]].

## Related

- [[concepts/react-loop|ReAct Loop]]
- [[concepts/workflows-vs-agents|Workflows vs. Agents]]
- [[concepts/tool-use-and-aci|Tool Use and ACI Design]]
- [[architecture/overview|Architecture Overview]]
- [[index|Wiki Index]]
