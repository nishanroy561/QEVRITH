# Phase 2 Context — Minimal Working End-to-End Baseline

**Phase**: 2 of 6 (`AGT-01`, `AGT-02`, `AGT-03`, `AGT-04`)
**Date**: 2026-12-23
**Status**: Locked via `gsd-discuss-phase`

## Locked Decisions

1. **Free & Open-Source Compatible LLM Adapter (`OpenAICompatibleModelClient`)**:
   - Implement an `httpx.AsyncClient`-based OpenAI-compatible `/chat/completions` adapter in `src/adapters/llm_client.py`.
   - Configurable `model_base_url` in `AppSettings` defaulting to `http://localhost:11434/v1` (free local **Ollama** on Apple M5; also compatible with LM Studio, vLLM, `llama.cpp`, Groq, OpenRouter, and OpenAI).
   - Optional `api_key: SecretStr | None = None` (local servers like Ollama require no key).
   - Deterministically tested via `httpx.MockTransport` with zero live or paid API calls.

2. **Typed `RunOutcome` on All Termination Paths**:
   - `run_agent(...)` in `src/core/loop.py` always returns a typed `RunOutcome`:
     - `status="completed"` when the model returns without requesting further tools (`end_turn` or empty `tool_calls`).
     - `status="max_turns_reached"` when `config.max_turns` is exhausted while tools are still being requested.
     - `status="error"` if `ModelClient.complete(...)` raises an unexpected error.
   - All termination paths preserve accumulated `TokenUsage`, `TraceEvent`s, and `messages`.

3. **Workspace-Relative Path Convention**:
   - `LocalWorkspace` enforces strictly workspace-relative POSIX paths (1:1 parity with Phase 1 `InMemoryWorkspace`), plus `Path.resolve().is_relative_to(root_resolved)` to block symlink escapes on real disks.
