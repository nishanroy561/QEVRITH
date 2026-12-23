---
title: Tool Use and ACI Design
type: concept
status: active
created: 2026-12-23
updated: 2026-12-23
tags:
  - tools
  - aci
  - prompts
sources:
  - docs/raw/how_to_use_tools.md
  - docs/raw/building_effectoive_agents.md
  - docs/raw/how_to_build_an_agent.md
---

# Tool Use and ACI Design

Tool use (function calling) lets an LLM invoke external capabilities by returning structured tool requests that are executed either by your application or by the model provider.

## Execution Model: Client vs. Server Tools

- **Client tools**: Include user-defined tools (with custom JSON `input_schema`) and provider-trained client schemas (e.g., `bash`, `text_editor`). The model returns `stop_reason: "tool_use"` with `tool_use` blocks; your application executes the function and returns a `tool_result` block (setting an error flag if execution fails).
- **Server tools**: Tools such as `web_search`, `web_fetch`, `code_execution`, and `tool_search` run on the provider's infrastructure and return results directly without client handler code.

## Control & Schema Fidelity

- **`tool_choice`**: Defaults to `{"type": "auto"}` (model decides whether to call a tool or reply directly). Can be constrained via `any`, `tool`, `none`, or `disable_parallel_tool_use: true`.
- **Strict schemas**: Setting `strict: true` on custom tool definitions enforces schema adherence on generated arguments.
- **Prompt steering**: System-prompt instructions nudge triggering thresholds (e.g., *"Use the tools to investigate before responding"* vs. conservative triggering).

## Token & Cost Accounting

Tool use adds input tokens across three surfaces beyond regular conversation text:
1. The `tools` parameter (names, descriptions, JSON schemas).
2. `tool_use` and `tool_result` content blocks in the message history.
3. A hidden tool-use system prompt injected automatically when `tools` are provided (~285–804 tokens depending on the model and `tool_choice` mode), plus usage-based charges for server-side tools.

## Agent-Computer Interface (ACI) Engineering

Anthropic's *Building Effective Agents* and Amp's *How to Build an Agent* emphasize treating **ACI** with the same rigor as human-computer interfaces (HCI):

- **Write docstrings for a junior engineer**: Make tool names, parameter descriptions, edge cases, and boundaries between tools unmistakable.
- **Minimize formatting overhead**: Avoid formats that force the model to count line numbers (e.g., unified diff chunk headers) or escape code heavily inside JSON. Exact string replacement (`old_str` -> `new_str`) or natural text/markdown formats reduce model errors.
- **Poka-yoke tool arguments**: Design parameters so invalid states are hard to express. For example, requiring **absolute filepaths** eliminates relative-path errors after directory changes.
- **Test empirically**: Inspect actual model tool-call failures on example inputs and iterate on the tool schema and error messages.

## Related

- [[concepts/workflows-vs-agents|Workflows vs. Agents]]
- [[concepts/minimal-agent-loops|Minimal Agent Loops]]
- [[architecture/overview|Architecture Overview]]
- [[index|Wiki Index]]
