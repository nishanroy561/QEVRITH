# Raw Source Archive (`docs/raw/`)

`docs/raw/` is the immutable primary-source archive for this project.

## What Belongs Here

- Research papers and technical reports (`.pdf`, `.md`, `.txt`)
- Dataset cards, licensing notes, and provenance snapshots
- Blog clips, vendor documentation snapshots, and external specs

## Immutability Rule

- Files in `docs/raw/` are **read-only** for agents. Never edit, rewrite, or delete existing raw sources.
- Synthesized takeaways, summaries, and cross-references belong in `docs/wiki/` (with `sources` pointing back to the raw filename), never as edits inside `docs/raw/`.

## Naming & Ingestion

- Name new files with an ISO date prefix and short kebab-case slug: `YYYY-MM-DD-short-slug.md` (or `.pdf`).
- After placing a new file in `docs/raw/`, run the **Ingest** workflow defined in `AGENTS.md` to synthesize it into `docs/wiki/` and record the ingest in `docs/wiki/log.md`.
