import shutil
from pathlib import Path

from src.adapters import PytestRunner
from src.schemas import EvalTask, RunTestsRequest


def grade_workspace(
    task: EvalTask,
    workspace_dir: Path,
    *,
    timeout_seconds: float = 15.0,
) -> tuple[bool, bool, bool]:
    """Restore immutable tests/ from task.fixture_path and grade fail_to_pass + pass_to_pass."""
    src_tests = task.fixture_path / "tests"
    dst_tests = workspace_dir / "tests"
    if dst_tests.exists():
        shutil.rmtree(dst_tests)
    if src_tests.is_dir():
        shutil.copytree(
            src_tests,
            dst_tests,
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
        )

    runner = PytestRunner(workspace_dir, timeout_seconds=timeout_seconds)
    fail_to_pass_ok = all(
        runner.run_tests(RunTestsRequest(target=nodeid)).passed for nodeid in task.fail_to_pass
    )
    pass_to_pass_ok = all(
        runner.run_tests(RunTestsRequest(target=nodeid)).passed for nodeid in task.pass_to_pass
    )
    return (fail_to_pass_ok and pass_to_pass_ok), fail_to_pass_ok, pass_to_pass_ok
