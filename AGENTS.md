# AGENTS.md

Operating rules and workflows for agents working in this repository.

## Verification Commands

Run all four checks after any code or config change; every command must exit `0` before work is complete:

```sh
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
```

## Anti-ML-Slop Rules

1. **Synthetic Fixtures First**: Always test pipelines, parsers, scorers, and eval or training loops on tiny, deterministic synthetic fixtures in `tests/` before running against real datasets or live LLM APIs.
2. **Full Metric Provenance**: Never report an evaluation or training metric without all four fields:
   - **Baseline comparison** (reference model/heuristic and delta)
   - **Random seed**
   - **Exact dataset slice** (name, split, size or content hash)
   - **Model & hardware metadata** (model ID/checkpoint, precision/quantization, device)
3. **Secrets & Boundary Validation**:
   - Never hardcode API keys or credentials; load all secrets and runtime config through `src.schemas.AppSettings` (`SecretStr`).
   - Never pass unvalidated `dict` payloads across module boundaries (`src/adapters/`, `src/core/`, `src/evals/`, `src/api/`); parse external inputs at the boundary into Pydantic models defined in `src/schemas/`.

## Obsidian LLM Wiki Harness

Knowledge lives in two directories with strict ownership boundaries:

- `docs/raw/` — Immutable source archive (papers, dataset notes, blog clips, specs). Read-only for agents; see `docs/raw/README.md` before adding or reading sources.
- `docs/wiki/` — LLM-owned Obsidian vault. Start navigation at `docs/wiki/index.md`. Use YAML frontmatter (`title`, `type`, `status`, `created`, `updated`, `tags`, `sources`) and `[[wikilinks]]` (escape pipes inside Markdown tables as `[[path/note\|Alias]]`).

### Workflows

- **Ingest**: Read new immutable source(s) in `docs/raw/` -> create or update notes in `docs/wiki/` with frontmatter, `sources` references, and `[[wikilinks]]` -> update `docs/wiki/index.md` -> append a dated entry to `docs/wiki/log.md`.
- **Query**: Start at `docs/wiki/index.md` -> follow `[[wikilinks]]` to relevant notes (consult `docs/raw/` when primary verification is needed) -> write durable synthesized findings back into `docs/wiki/` and log the update in `docs/wiki/log.md`.
- **Lint**: Validate YAML frontmatter across `docs/wiki/`, verify all `[[wikilinks]]` resolve to existing notes and no orphan notes are missing from `docs/wiki/index.md`, flag contradictions, incomplete experiment rows (missing baseline, seed, slice, or model/hardware), and un-ingested `docs/raw/` sources -> record the lint pass in `docs/wiki/log.md`.
