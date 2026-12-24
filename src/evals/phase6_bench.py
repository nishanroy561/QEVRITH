from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import random
import re
import tempfile
import time
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.evals.wiki_lint import check_wiki_vault
from src.schemas import DatasetSlice, ModelHardwareMetadata

_NAIVE_WIKILINK_RE = re.compile(r"\[\[([^\]]+)\]\]")

_VALID_FM = (
    "---\n"
    "title: Note\n"
    "type: note\n"
    "status: active\n"
    "created: 2026-12-24\n"
    "updated: 2026-12-24\n"
    "tags: [wiki]\n"
    "sources: []\n"
    "---\n"
)


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _VaultCase(_StrictModel):
    case_id: str
    kind: Literal["valid", "defect"]
    wiki_files: dict[str, str]
    raw_files: dict[str, str]


class Phase6ArmMetrics(_StrictModel):
    """Observed metrics for one Phase 6 wiki-lint arm."""

    arm_name: str
    valid_pass_rate: float = Field(ge=0.0, le=1.0)
    defect_catch_rate: float = Field(ge=0.0, le=1.0)
    mean_latency_ms: float = Field(ge=0.0)
    p95_latency_ms: float = Field(ge=0.0)
    total_latency_ms: float = Field(ge=0.0)
    cost_usd: float = Field(ge=0.0)


class Phase6BenchmarkResult(_StrictModel):
    """Reproducible Phase 6 benchmark result with full provenance."""

    seed: int
    dataset_slice: DatasetSlice
    hardware: ModelHardwareMetadata
    baseline: Phase6ArmMetrics
    candidate: Phase6ArmMetrics
    delta_valid_pass_rate: float = Field(ge=-1.0, le=1.0)
    delta_defect_catch_rate: float = Field(ge=-1.0, le=1.0)


def _build_cases() -> list[_VaultCase]:
    return [
        _VaultCase(
            case_id="v01",
            kind="valid",
            wiki_files={
                "index.md": _VALID_FM + "- [[concepts/a|Note A]]\n",
                "concepts/a.md": _VALID_FM + "# Note A\n",
            },
            raw_files={},
        ),
        _VaultCase(
            case_id="v02",
            kind="valid",
            wiki_files={
                "index.md": _VALID_FM + "| Link |\n| --- |\n| [[concepts/a\\|Alias]] |\n",
                "concepts/a.md": _VALID_FM + "# Note A\n",
            },
            raw_files={},
        ),
        _VaultCase(
            case_id="v03",
            kind="valid",
            wiki_files={
                "index.md": _VALID_FM
                + "- [[concepts/a]]\nInline `[[ignored/inline]]`\n```md\n[[ignored/fenced]]\n```\n",
                "concepts/a.md": _VALID_FM + "# Note A\n",
            },
            raw_files={},
        ),
        _VaultCase(
            case_id="v04",
            kind="valid",
            wiki_files={
                "index.md": _VALID_FM + "- [[experiments/log]]\n- [[concepts/a]]\n",
                "concepts/a.md": _VALID_FM + "Source: docs/raw/source.md\n",
                "experiments/log.md": _VALID_FM
                + "| Date | ID | Hyp | Baseline | Metric | Seed | Slice | Model | Notes |\n"
                + "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
                + "| 2026-12-24 | EXP-1 | H | base | +0.5 | 42 | s1/dev/n=2 | local | ok |\n",
            },
            raw_files={"README.md": "# Raw\n", "source.md": "# Source\n"},
        ),
        _VaultCase(
            case_id="d01",
            kind="defect",
            wiki_files={
                "index.md": _VALID_FM + "- [[concepts/a]]\n",
                "concepts/a.md": "# Missing Frontmatter\n",
            },
            raw_files={},
        ),
        _VaultCase(
            case_id="d02",
            kind="defect",
            wiki_files={"index.md": _VALID_FM + "- [[missing/note]]\n"},
            raw_files={},
        ),
        _VaultCase(
            case_id="d03",
            kind="defect",
            wiki_files={
                "index.md": _VALID_FM + "# Index\n",
                "orphan.md": _VALID_FM + "# Orphan\n",
            },
            raw_files={},
        ),
        _VaultCase(
            case_id="d04",
            kind="defect",
            wiki_files={"index.md": _VALID_FM + "# Index\n"},
            raw_files={"unreferenced.md": "# Unreferenced\n"},
        ),
        _VaultCase(
            case_id="d05",
            kind="defect",
            wiki_files={
                "index.md": _VALID_FM + "- [[experiments/log]]\n",
                "experiments/log.md": _VALID_FM
                + "| Date | ID | Hyp | Baseline | Metric | Seed | Slice | Model | Notes |\n"
                + "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
                + "| 2026-12-24 | EXP-X | H | base | m | TBD | N/A | local | bad |\n",
            },
            raw_files={},
        ),
        _VaultCase(
            case_id="d06",
            kind="defect",
            wiki_files={"index.md": _VALID_FM + "- [[concepts/a#section]]\n"},
            raw_files={},
        ),
    ]


def _run_naive_baseline(wiki_dir: Path) -> list[str]:
    violations: list[str] = []
    for note in sorted(wiki_dir.rglob("*.md")):
        text = note.read_text(encoding="utf-8")
        for raw in _NAIVE_WIKILINK_RE.findall(text):
            target = raw.split("|", 1)[0].strip()
            if not (wiki_dir / f"{target}.md").is_file():
                violations.append(f"broken: {target}")
    return violations


def _materialize_case(root: Path, case: _VaultCase) -> tuple[Path, Path]:
    wiki_dir = root / "wiki"
    raw_dir = root / "raw"
    wiki_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)

    for rel, content in case.wiki_files.items():
        path = wiki_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    for rel, content in case.raw_files.items():
        path = raw_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    return wiki_dir, raw_dir


def _p95(values: list[float]) -> float:
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil(0.95 * len(ordered)) - 1))
    return ordered[idx]


def run_phase6_benchmark(seed: int = 42) -> Phase6BenchmarkResult:
    """Run the reproducible Phase 6 wiki-lint benchmark against a naive regex baseline."""
    cases = _build_cases()
    digest = hashlib.sha256(
        json.dumps([c.model_dump() for c in cases], sort_keys=True).encode("utf-8")
    ).hexdigest()[:12]
    rng = random.Random(seed)
    ordered = list(cases)
    rng.shuffle(ordered)

    baseline_valid_ok = 0
    baseline_defect_caught = 0
    baseline_latencies: list[float] = []

    candidate_valid_ok = 0
    candidate_defect_caught = 0
    candidate_latencies: list[float] = []

    valid_total = sum(1 for c in ordered if c.kind == "valid")
    defect_total = sum(1 for c in ordered if c.kind == "defect")

    with tempfile.TemporaryDirectory(prefix="qevrith-p6-") as tmp:
        tmp_root = Path(tmp)
        for case in ordered:
            case_dir = tmp_root / case.case_id
            wiki_dir, raw_dir = _materialize_case(case_dir, case)

            t0 = time.perf_counter()
            b_violations = _run_naive_baseline(wiki_dir)
            baseline_latencies.append((time.perf_counter() - t0) * 1000.0)
            if case.kind == "valid" and not b_violations:
                baseline_valid_ok += 1
            elif case.kind == "defect" and b_violations:
                baseline_defect_caught += 1

            t1 = time.perf_counter()
            c_violations = check_wiki_vault(wiki_dir, raw_dir)
            candidate_latencies.append((time.perf_counter() - t1) * 1000.0)
            if case.kind == "valid" and not c_violations:
                candidate_valid_ok += 1
            elif case.kind == "defect" and c_violations:
                candidate_defect_caught += 1

    b_valid_rate = baseline_valid_ok / valid_total
    b_defect_rate = baseline_defect_caught / defect_total
    c_valid_rate = candidate_valid_ok / valid_total
    c_defect_rate = candidate_defect_caught / defect_total

    baseline = Phase6ArmMetrics(
        arm_name="baseline#naive-regex-link-check",
        valid_pass_rate=round(b_valid_rate, 3),
        defect_catch_rate=round(b_defect_rate, 3),
        mean_latency_ms=round(sum(baseline_latencies) / len(baseline_latencies), 4),
        p95_latency_ms=round(_p95(baseline_latencies), 4),
        total_latency_ms=round(sum(baseline_latencies), 4),
        cost_usd=0.0,
    )
    candidate = Phase6ArmMetrics(
        arm_name="candidate#qevrith-wiki-lint-strict",
        valid_pass_rate=round(c_valid_rate, 3),
        defect_catch_rate=round(c_defect_rate, 3),
        mean_latency_ms=round(sum(candidate_latencies) / len(candidate_latencies), 4),
        p95_latency_ms=round(_p95(candidate_latencies), 4),
        total_latency_ms=round(sum(candidate_latencies), 4),
        cost_usd=0.0,
    )

    return Phase6BenchmarkResult(
        seed=seed,
        dataset_slice=DatasetSlice(
            name="phase6-wiki-lint-v1",
            split="dev",
            size=len(cases),
            content_hash=f"sha256:{digest}",
        ),
        hardware=ModelHardwareMetadata(
            model_id="none (local wiki-lint bench)",
            precision="N/A",
            device=f"{platform.system()} {platform.machine()} / Python {platform.python_version()}",
        ),
        baseline=baseline,
        candidate=candidate,
        delta_valid_pass_rate=round(c_valid_rate - b_valid_rate, 3),
        delta_defect_catch_rate=round(c_defect_rate - b_defect_rate, 3),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run reproducible Phase 6 wiki-lint benchmark.")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    result = run_phase6_benchmark(seed=args.seed)
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
