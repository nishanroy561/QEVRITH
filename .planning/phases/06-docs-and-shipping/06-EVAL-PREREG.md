# Phase 6 Eval Preregistration — Obsidian Wiki Lint & Provenance Gate Benchmark

**Date**: 2026-12-24
**Phase**: Phase 6 (`DOC-01` .. `DOC-04`)
**Status**: Frozen prior to execution

## Bars

`lesson: Strict Obsidian wiki lint (check_wiki_vault) catches 100% of frontmatter, broken-link, orphan, raw-ingestion, and experiment-provenance defects with zero false positives on escaped table links and code-block examples.`

- `valid_pass_rate >= 1.00` (4/4 valid vaults report 0 violations)
- `defect_catch_rate >= 1.00` (6/6 defect vaults caught)
- `delta_defect_catch_rate > 0.50` over `baseline#naive-regex-link-check`
- `paid_cost_usd == 0.00`

## Decisions

- `if all bars pass`: `PROCEED` to final `v1.0` commit/tag.
- `if any bar misses`: Fix `src/evals/wiki_lint.py` before final commit.

## Arms

- `baseline#naive-regex-link-check`: Naive raw regex `\[\[([^\]]+)\]\]` link checker (no code-block stripping, no escaped `\|` handling, no frontmatter/orphan/raw/provenance checks), `$0.00`.
- `candidate#qevrith-wiki-lint-strict`: `src.evals.wiki_lint.check_wiki_vault`, `$0.00`.

## Pilot & Cost

- `seed: 42`
- `paid: $0.00`
- `meter: local CPU (Apple M5 Darwin arm64)`

## Dataset Slice (`phase6-wiki-lint-v1` / `dev` / `n=10`)

1. `v01`: Minimal valid vault (`index.md` + linked note with 7-field frontmatter) -> `0` violations
2. `v02`: Valid vault with escaped table wikilink `[[concepts/a\|Alias]]` -> `0` violations
3. `v03`: Valid vault with fenced + inline code examples containing `[[not/a/link]]` -> `0` violations
4. `v04`: Valid vault with `docs/raw/source.md` ingested + complete `experiments/log.md` row -> `0` violations
5. `d01`: Defect vault with note missing required YAML frontmatter keys -> caught (`>= 1` violation)
6. `d02`: Defect vault with broken `[[missing/note]]` wikilink -> caught (`>= 1` violation)
7. `d03`: Defect vault with orphan note missing from `index.md` -> caught (`>= 1` violation)
8. `d04`: Defect vault with un-ingested `raw/unreferenced.md` -> caught (`>= 1` violation)
9. `d05`: Defect vault with incomplete `experiments/log.md` row (`TBD` seed / `N/A` slice) -> caught (`>= 1` violation)
10. `d06`: Defect vault with broken `[[concepts/a#section]]` missing note -> caught (`>= 1` violation)
