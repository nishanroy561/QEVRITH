---
title: Workflows vs. Agents
type: concept
status: active
created: 2026-12-23
updated: 2026-12-23
tags:
  - architecture
  - agents
  - workflows
sources:
  - docs/raw/building_effectoive_agents.md
---

# Workflows vs. Agents

Anthropic's *Building Effective Agents* (December 2024; carrying an author note that much of the tooling landscape has since evolved toward Claude Managed Agents) draws a sharp architectural boundary under the umbrella of **agentic systems**:

- **Workflows**: LLMs and tools orchestrated through **predefined code paths**. Best for well-defined tasks where predictability and consistency matter.
- **Agents**: LLMs **dynamically direct their own processes and tool usage**, operating in a loop based on environmental feedback. Best for open-ended problems where the number of steps cannot be hardcoded.

> [!tip] Start Simple
> Find the simplest solution possible and add complexity only when evaluation shows it improves outcomes. Single LLM calls with retrieval and in-context examples are often enough before introducing workflows or autonomous agents.

## Foundational Building Block: The Augmented LLM

An LLM enhanced with **retrieval**, **tools**, and **memory**, where the model actively generates queries, selects tools, and decides what to retain. Success depends on tailoring these augmentations to the task and providing a clear, well-documented interface (e.g., via MCP).

## Five Composable Workflow Patterns

| Pattern | Mechanism | Best Fit |
| --- | --- | --- |
| **Prompt Chaining** | Sequential LLM calls with optional programmatic gates | Tasks cleanly decomposable into fixed subtasks; trading latency for higher accuracy |
| **Routing** | Classify input and dispatch to specialized prompts/models | Distinct input categories (e.g., support intents, or small vs. frontier model routing) |
| **Parallelization** | **Sectioning** (independent subtasks) or **Voting** (diverse attempts) | Parallelizable checks (guardrails, multi-aspect evals) or higher-confidence consensus |
| **Orchestrator-Workers** | Central LLM dynamically breaks down tasks and delegates to workers | Complex tasks where subtasks cannot be predicted ahead of time (e.g., multi-file coding) |
| **Evaluator-Optimizer** | Generator LLM + evaluator LLM iterating in a feedback loop | Tasks with clear evaluation criteria where iterative critique measurably improves output |

## Autonomous Agents in Production

- **Ground truth at every step**: Agents rely on real environmental feedback (tool results, test output, command execution) to assess progress.
- **Guardrails & stopping conditions**: Autonomy increases cost and the risk of compounding errors; enforce max-iteration bounds, sandboxed execution, and human checkpoints.
- **Three core principles**: Keep the design **simple**, keep planning steps **transparent**, and invest heavily in the **Agent-Computer Interface (ACI)** ([[concepts/tool-use-and-aci|Tool Use and ACI Design]]). Start with direct LLM APIs before adopting heavy frameworks that obscure prompts and responses.

## Related

- [[concepts/react-loop|ReAct Loop]]
- [[concepts/tool-use-and-aci|Tool Use and ACI Design]]
- [[concepts/minimal-agent-loops|Minimal Agent Loops]]
- [[architecture/overview|Architecture Overview]]
- [[index|Wiki Index]]
