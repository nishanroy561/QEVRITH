from __future__ import annotations

import re
from pathlib import Path

REQUIRED_FRONTMATTER_KEYS = frozenset(
    {"title", "type", "status", "created", "updated", "tags", "sources"}
)
_FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---", re.DOTALL)
_FRONTMATTER_KEY_RE = re.compile(r"^([a-zA-Z0-9_-]+):", re.MULTILINE)
_FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_WIKILINK_RE = re.compile(r"\[\[([^\]]+)\]\]")


def parse_frontmatter_keys(text: str) -> set[str]:
    """Extract top-level YAML frontmatter keys from a Markdown document."""
    match = _FRONTMATTER_RE.match(text)
    if match is None:
        return set()
    return set(_FRONTMATTER_KEY_RE.findall(match.group(1)))


def extract_wikilinks(text: str) -> list[str]:
    """Extract normalized Obsidian wikilink targets outside code spans and fenced blocks."""
    stripped = _FENCED_CODE_RE.sub("", text)
    stripped = _INLINE_CODE_RE.sub("", stripped)
    targets: list[str] = []
    for raw in _WIKILINK_RE.findall(stripped):
        target = raw.split("|", 1)[0].rstrip("\\").split("#", 1)[0].strip()
        if target.endswith(".md"):
            target = target[:-3]
        if target:
            targets.append(target)
    return targets


def check_wiki_vault(wiki_dir: Path, raw_dir: Path) -> list[str]:
    """Validate frontmatter, wikilinks, orphans, raw ingestion, and experiment provenance."""
    violations: list[str] = []
    wiki_files = sorted(p for p in wiki_dir.rglob("*.md") if p.is_file())
    if not wiki_files:
        return ["No markdown files found in wiki directory"]

    all_wiki_text_parts: list[str] = []
    for note in wiki_files:
        rel = note.relative_to(wiki_dir).as_posix()
        text = note.read_text(encoding="utf-8")
        all_wiki_text_parts.append(text)

        keys = parse_frontmatter_keys(text)
        missing_keys = sorted(REQUIRED_FRONTMATTER_KEYS - keys)
        if missing_keys:
            violations.append(f"{rel}: missing frontmatter keys {missing_keys}")

        for target in extract_wikilinks(text):
            if not (wiki_dir / f"{target}.md").is_file():
                violations.append(f"{rel}: broken wikilink [[{target}]]")

    index_path = wiki_dir / "index.md"
    if not index_path.is_file():
        violations.append("index.md: missing index file")
    else:
        indexed = set(extract_wikilinks(index_path.read_text(encoding="utf-8")))
        for note in wiki_files:
            rel_stem = note.relative_to(wiki_dir).with_suffix("").as_posix()
            if rel_stem in {"index", "log"}:
                continue
            if rel_stem not in indexed:
                violations.append(f"{rel_stem}.md: orphan note missing from index.md")

    combined_wiki_text = "\n".join(all_wiki_text_parts)
    if raw_dir.is_dir():
        for raw_file in sorted(raw_dir.glob("*.md")):
            if raw_file.name == "README.md":
                continue
            if raw_file.name not in combined_wiki_text:
                violations.append(f"docs/raw/{raw_file.name}: un-ingested raw source")

    exp_log = wiki_dir / "experiments" / "log.md"
    if exp_log.is_file():
        for lineno, line in enumerate(exp_log.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.startswith("| 20"):
                continue
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) < 9:
                violations.append(f"experiments/log.md:{lineno}: expected >=9 table cells")
                continue
            for idx, label in (
                (3, "Baseline"),
                (4, "Metric & Delta"),
                (5, "Seed"),
                (6, "Dataset Slice"),
                (7, "Model & Hardware"),
            ):
                val = cells[idx]
                if not val or val.upper() == "TBD":
                    violations.append(f"experiments/log.md:{lineno}: empty/TBD {label}")
            if cells[5].upper() == "N/A" or cells[6].upper() == "N/A":
                violations.append(f"experiments/log.md:{lineno}: N/A seed or dataset slice")

    return violations
