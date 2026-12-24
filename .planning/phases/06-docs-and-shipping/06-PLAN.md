# Phase 6 Execution Plan: Documentation, Portfolio Polish, and Final Shipping

**Phase**: 6 (`06-docs-and-shipping`)
**Context**: `.planning/phases/06-docs-and-shipping/06-CONTEXT.md`
**Goal**: Ship portfolio-ready documentation (`README.md`), two Obsidian ADRs in `docs/wiki/decisions/`, a permanent `tests/test_wiki_lint.py` gate, and a clean `docs/wiki/` lint & shipping check.

## Tasks

### Task 1: Permanent Wiki Lint Test (`tests/test_wiki_lint.py`)
- **Action**: Write fast (`< 1s`) deterministic pytest checks covering `docs/wiki/` and `docs/raw/`:
  1. YAML frontmatter check: all `.md` files under `docs/wiki/` (except `docs/wiki/index.md` and `docs/wiki/log.md` if they omit `sources`, or verify exact frontmatter schema used in `docs/wiki/`) contain required keys (`title`, `type`, `status`, `created`, `updated`, `tags`, `sources`).
  2. `[[wikilink]]` resolution: extract all `[[target]]` / `[[target|alias]]` / `[[target\|alias]]` links across `docs/wiki/**/*.md` and assert each resolves to an existing `.md` file under `docs/wiki/`.
  3. Index coverage (no orphans): every `.md` note in `docs/wiki/` (excluding `index.md` and `log.md`) is linked from `docs/wiki/index.md`.
  4. Raw source ingestion: every `docs/raw/*.md` (excluding `README.md`) is referenced in at least one `docs/wiki/` note.
  5. Experiment provenance: every row in `docs/wiki/experiments/log.md` has non-empty baseline, seed, dataset slice, and model/hardware cells.
- **Verification**: `uv run pytest tests/test_wiki_lint.py` (initially red/reveals any pre-existing lint gaps, then green once ADRs & `index.md` are updated).

### Task 2: Architecture Decision Records (`docs/wiki/decisions/`)
- **Action**:
  1. Create `docs/wiki/decisions/0001-workspace-relative-paths.md` with 7-field YAML frontmatter (`type: decision`, `status: accepted`) and `[[wikilinks]]`.
  2. Create `docs/wiki/decisions/0002-structured-tools-over-bash.md` with 7-field YAML frontmatter (`type: decision`, `status: accepted`) and `[[wikilinks]]`.
  3. Link both ADRs from `docs/wiki/index.md` and `docs/wiki/concepts/minimal-agent-loops.md`.

### Task 3: Portfolio `README.md`
- **Action**: Create root `README.md` containing:
  - Concise project summary and feature list.
  - Mermaid architecture diagram matching `src/` module boundaries.
  - Zero-key Quickstart (`scripts/demo.py`, `qevrith` CLI, FastAPI server, Docker build/run, local Ollama `qwen2.5-coder:7b`).
  - Guardrails & security model summary.
  - Provenance-complete benchmark summary table (`EXP-001`–`EXP-006`) sourced strictly from `docs/wiki/experiments/log.md`.

### Task 4: Wiki Finalization & Full Quality Gate Verification
- **Action**:
  1. Update `docs/wiki/index.md`, `docs/wiki/architecture/overview.md`, and `docs/wiki/log.md` (recording the Phase 6 lint pass and `v1.0` readiness).
  2. Update `.planning/STATE.md` and create `.planning/phases/06-docs-and-shipping/06-SUMMARY.md`.
- **Verification**:
  - `uv run ruff check .` -> exit `0`
  - `uv run ruff format --check .` -> exit `0`
  - `uv run pyright` -> exit `0`
  - `uv run pytest` -> exit `0`

## Edge Cases & Failure Modes
1. **Escaped table wikilinks (`[[path/note\|Alias]]`)**: Parser in `tests/test_wiki_lint.py` must strip trailing `\` before `|` when resolving targets.
2. **Code-block false positives in wikilink/frontmatter parsing**: Strip fenced code blocks (`` ```...``` ``) and inline code spans before extracting `[[wikilinks]]` so syntax examples in documentation do not trigger false broken-link failures.
3. **Stale numbers or unverified claims in `README.md`**: Every metric, seed, slice, and model/hardware string in `README.md` must match `docs/wiki/experiments/log.md` verbatim.
4. **No runtime drift**: `git diff src/ scripts/` must remain empty.

## Re-plan if:
- `tests/test_wiki_lint.py` uncovers broken links or missing frontmatter in existing `docs/wiki/` notes outside `decisions/`/`index.md`/`log.md` that require substantive content changes beyond minor link/frontmatter fixes.
- Any existing test in `tests/` fails after documentation updates.
