import hashlib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from src.schemas import DatasetSlice, EvalTask

_IGNORED_PARTS = {"__pycache__", ".pytest_cache"}


class _TaskManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    task_id: str = Field(min_length=1)
    instruction: str = Field(min_length=1)
    fail_to_pass: tuple[str, ...] = Field(min_length=1)
    pass_to_pass: tuple[str, ...] = ()


def _is_ignored(path: Path) -> bool:
    return any(part in _IGNORED_PARTS for part in path.parts) or path.suffix == ".pyc"


def load_eval_suite(
    fixtures_dir: Path,
    *,
    name: str = "qevrith-tier0-v1",
    split: str = "dev",
) -> tuple[tuple[EvalTask, ...], DatasetSlice]:
    """Load sorted EvalTasks from fixtures_dir and compute a canonical SHA-256 DatasetSlice."""
    root = fixtures_dir.resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"fixtures directory not found: {fixtures_dir}")

    tasks: list[EvalTask] = []
    hasher = hashlib.sha256()

    for task_dir in sorted(p for p in root.iterdir() if p.is_dir() and not _is_ignored(p)):
        manifest_path = task_dir / "task.json"
        if not manifest_path.is_file():
            raise FileNotFoundError(f"missing task.json in {task_dir}")
        manifest = _TaskManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
        tasks.append(
            EvalTask(
                task_id=manifest.task_id,
                instruction=manifest.instruction,
                fixture_path=task_dir,
                fail_to_pass=manifest.fail_to_pass,
                pass_to_pass=manifest.pass_to_pass,
            )
        )

        for file_path in sorted(p for p in task_dir.rglob("*") if p.is_file()):
            rel = file_path.relative_to(task_dir)
            if _is_ignored(rel):
                continue
            hasher.update(task_dir.name.encode("utf-8"))
            hasher.update(rel.as_posix().encode("utf-8"))
            hasher.update(file_path.read_bytes())

    if not tasks:
        raise ValueError(f"no eval fixtures found in {fixtures_dir}")

    dataset_slice = DatasetSlice(
        name=name,
        split=split,
        size=len(tasks),
        content_hash=f"sha256:{hasher.hexdigest()[:12]}",
    )
    return tuple(tasks), dataset_slice
