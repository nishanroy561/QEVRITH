from __future__ import annotations

from pathlib import Path

from src.evals.phase6_bench import run_phase6_benchmark
from src.evals.wiki_lint import check_wiki_vault


def test_wiki_lint_detects_synthetic_violations(tmp_path: Path) -> None:
    wiki = tmp_path / "wiki"
    raw = tmp_path / "raw"
    (wiki / "experiments").mkdir(parents=True)
    raw.mkdir(parents=True)

    (raw / "unreferenced.md").write_text("# Unreferenced\n", encoding="utf-8")
    (wiki / "index.md").write_text(
        "---\ntitle: Index\ntype: index\nstatus: active\ncreated: 2026-12-24\n"
        "updated: 2026-12-24\ntags: [index]\nsources: []\n---\n- [[missing/note]]\n",
        encoding="utf-8",
    )
    (wiki / "orphan.md").write_text("# Orphan without frontmatter\n", encoding="utf-8")
    (wiki / "experiments" / "log.md").write_text(
        "---\ntitle: Exp\ntype: experiments\nstatus: active\ncreated: 2026-12-24\n"
        "updated: 2026-12-24\ntags: [exp]\nsources: []\n---\n"
        "| Date | ID | Hyp | Baseline | Metric | Seed | Slice | Model | Notes |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| 2026-12-24 | EXP-X | H | base | m | TBD | N/A | local | note |\n",
        encoding="utf-8",
    )

    violations = check_wiki_vault(wiki, raw)
    joined = "\n".join(violations)
    assert "missing frontmatter keys" in joined
    assert "broken wikilink [[missing/note]]" in joined
    assert "orphan note missing from index.md" in joined
    assert "un-ingested raw source" in joined
    assert "empty/TBD Seed" in joined
    assert "N/A seed or dataset slice" in joined


def test_wiki_lint_handles_escaped_table_wikilinks(tmp_path: Path) -> None:
    wiki = tmp_path / "wiki"
    raw = tmp_path / "raw"
    (wiki / "concepts").mkdir(parents=True)
    raw.mkdir(parents=True)

    fm = (
        "---\ntitle: T\ntype: note\nstatus: active\ncreated: 2026-12-24\n"
        "updated: 2026-12-24\ntags: [t]\nsources: []\n---\n"
    )
    (wiki / "concepts" / "a.md").write_text(fm + "# A\n", encoding="utf-8")
    (wiki / "index.md").write_text(
        fm
        + "| Link |\n| --- |\n| [[concepts/a\\|Alias]] |\n"
        + "Inline `[[ignored/inline]]`\n```md\n[[ignored/fenced]]\n```\n",
        encoding="utf-8",
    )

    assert check_wiki_vault(wiki, raw) == []


def test_repo_wiki_passes_lint() -> None:
    violations = check_wiki_vault(Path("docs/wiki"), Path("docs/raw"))
    assert violations == []


def test_required_phase6_artifacts_exist() -> None:
    readme = Path("README.md")
    adr1 = Path("docs/wiki/decisions/0001-workspace-relative-paths.md")
    adr2 = Path("docs/wiki/decisions/0002-structured-tools-over-bash.md")
    assert readme.is_file()
    assert adr1.is_file()
    assert adr2.is_file()

    content = readme.read_text(encoding="utf-8")
    for exp_id in ("EXP-001", "EXP-002", "EXP-003", "EXP-004", "EXP-005", "EXP-006"):
        assert exp_id in content
    assert "scripts/demo.py" in content
    assert "src.api.cli" in content


def test_phase6_benchmark_deterministic_and_passes_bars() -> None:
    first = run_phase6_benchmark(seed=42)
    second = run_phase6_benchmark(seed=42)
    assert first.dataset_slice.content_hash == second.dataset_slice.content_hash
    assert first.candidate.valid_pass_rate == 1.0
    assert first.candidate.defect_catch_rate == 1.0
    assert first.delta_defect_catch_rate > 0.5
    assert first.candidate.cost_usd == 0.0
