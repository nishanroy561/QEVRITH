---
title: ReAct Loop
type: concept
status: active
created: 2026-12-23
updated: 2026-12-23
tags:
  - agents
  - reasoning
  - react
sources:
  - docs/raw/synergizing.md
---

# ReAct Loop

**ReAct** (Synergizing Reasoning and Acting in Language Models; Yao et al., arXiv:2210.03629) interleaves verbal reasoning traces with task-specific environment actions in a single trajectory.

## Core Mechanism

Rather than treating reasoning (e.g., chain-of-thought prompting) and acting (e.g., action-plan generation) as separate capabilities, ReAct alternates between them:

- **Reasoning traces** help the model induce, track, and update action plans, and handle exceptions when observations diverge from expectations.
- **External actions** let the model query external sources (knowledge bases, APIs, or environments) to gather grounded observations instead of relying solely on parametric memory.

## Why Interleaving Matters

- **Curbs hallucination and error propagation**: Pure chain-of-thought reasoning can drift into compounding hallucinations when it lacks external grounding. Interleaved observations from a Wikipedia API on HotpotQA (question answering) and Fever (fact verification) anchor intermediate steps in retrieved facts.
- **Improves interpretability and trustworthiness**: Explicit reasoning traces make trajectories human-readable compared to action-only baselines.
- **Sample-efficient decision making**: In the ReAct abstract, prompting with 1–2 in-context examples outperformed imitation and reinforcement learning baselines by +34% absolute success rate on ALFWorld and +10% on WebShop.

## Related

- [[concepts/workflows-vs-agents|Workflows vs. Agents]]
- [[concepts/minimal-agent-loops|Minimal Agent Loops]]
- [[index|Wiki Index]]
