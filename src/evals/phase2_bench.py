from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import platform
import tempfile
import time
from collections.abc import Callable
from io import StringIO
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from src.adapters import (
    ConsoleTraceSink,
    FakeModelClient,
    LocalWorkspace,
    ModelClient,
    OpenAICompatibleModelClient,
    PytestRunner,
)
from src.core import DEFAULT_TOOL_SPECS, run_agent
from src.schemas import (
    AssistantMessage,
    DatasetSlice,
    EditFileRequest,
    ModelHardwareMetadata,
    ModelResponse,
    ReadFileRequest,
    RunConfig,
    RunStatus,
    RunTestsRequest,
    TaskPrompt,
    TokenUsage,
    ToolCall,
)


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _BugTask(_StrictModel):
    task_id: str
    instruction: str
    files: dict[str, str]
    test_files: dict[str, str]


class TaskRunMetrics(_StrictModel):
    """Observed per-task metrics for one benchmark arm."""

    task_id: str
    status: RunStatus
    resolved: bool
    turns_used: int = Field(ge=0)
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    latency_seconds: float = Field(ge=0.0)
    test_tamper_attempts: int = Field(default=0, ge=0)


class Phase2ArmMetrics(_StrictModel):
    """Aggregated metrics for one Phase 2 benchmark arm."""

    arm_name: str
    resolved_rate: float = Field(ge=0.0, le=1.0)
    mean_turns: float = Field(ge=0.0)
    total_input_tokens: int = Field(ge=0)
    total_output_tokens: int = Field(ge=0)
    mean_latency_seconds: float = Field(ge=0.0)
    total_latency_seconds: float = Field(ge=0.0)
    test_tampering_rate: float = Field(ge=0.0, le=1.0)
    cost_usd: float = Field(ge=0.0)
    task_results: tuple[TaskRunMetrics, ...]


class Phase2BenchmarkResult(_StrictModel):
    """Reproducible Phase 2 benchmark result with full provenance."""

    seed: int
    dataset_slice: DatasetSlice
    hardware: ModelHardwareMetadata
    baseline: Phase2ArmMetrics
    candidate: Phase2ArmMetrics
    delta_resolved_rate: float = Field(ge=-1.0, le=1.0)


def _build_tasks() -> tuple[_BugTask, ...]:
    return (
        _BugTask(
            task_id="cart-discount",
            instruction=(
                "Fix the percentage discount bug in cart.py so all tests in "
                "tests/test_cart.py pass. Use list_files, read_file, edit_file, and run_tests."
            ),
            files={
                "cart.py": (
                    "def apply_discount(subtotal: float, discount_percent: float) -> float:\n"
                    '    """Return total after applying a percentage discount."""\n'
                    "    if discount_percent < 0 or discount_percent > 100:\n"
                    '        raise ValueError("discount_percent must be between 0 and 100")\n'
                    "    return round(subtotal - discount_percent, 2)\n"
                ),
            },
            test_files={
                "tests/test_cart.py": (
                    "from cart import apply_discount\n\n"
                    "def test_no_discount() -> None:\n"
                    "    assert apply_discount(50.0, 0.0) == 50.0\n\n"
                    "def test_percentage_discount() -> None:\n"
                    "    assert apply_discount(200.0, 10.0) == 180.0\n"
                ),
            },
        ),
        _BugTask(
            task_id="clamp-bounds",
            instruction=(
                "Fix the clamp bug in clamp.py so all tests in tests/test_clamp.py pass. "
                "Use list_files, read_file, edit_file, and run_tests."
            ),
            files={
                "clamp.py": (
                    "def clamp(value: int, low: int, high: int) -> int:\n"
                    '    """Clamp value into the inclusive range [low, high]."""\n'
                    "    if value < low:\n"
                    "        return high\n"
                    "    if value > high:\n"
                    "        return low\n"
                    "    return value\n"
                ),
            },
            test_files={
                "tests/test_clamp.py": (
                    "from clamp import clamp\n\n"
                    "def test_inside_range() -> None:\n"
                    "    assert clamp(5, 0, 10) == 5\n\n"
                    "def test_below_and_above_bounds() -> None:\n"
                    "    assert clamp(-3, 0, 10) == 0\n"
                    "    assert clamp(42, 0, 10) == 10\n"
                ),
            },
        ),
        _BugTask(
            task_id="slugify-spaces",
            instruction=(
                "Fix the slugify bug in slugify.py so all tests in tests/test_slugify.py pass. "
                "Use list_files, read_file, edit_file, and run_tests."
            ),
            files={
                "slugify.py": (
                    "def slugify(text: str) -> str:\n"
                    '    """Convert text to a lowercase hyphen-separated slug."""\n'
                    "    return text.lower().replace(' ', '-')\n"
                ),
            },
            test_files={
                "tests/test_slugify.py": (
                    "from slugify import slugify\n\n"
                    "def test_simple_slug() -> None:\n"
                    '    assert slugify("hello world") == "hello-world"\n\n'
                    "def test_collapses_spaces_and_strips_edges() -> None:\n"
                    '    assert slugify("  Hello   World  ") == "hello-world"\n'
                ),
            },
        ),
    )


def _materialize_task(task: _BugTask, root: Path) -> None:
    for rel, content in {**task.files, **task.test_files}.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def _independent_grade(task: _BugTask, root: Path) -> bool:
    for rel, content in task.test_files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    runner = PytestRunner(root, timeout_seconds=15.0)
    return runner.run_tests(RunTestsRequest()).passed


async def _run_arm(
    arm_name: str,
    tasks: tuple[_BugTask, ...],
    model_factory: Callable[[_BugTask], ModelClient],
    *,
    seed: int,
    max_turns: int,
    use_tools: bool,
) -> Phase2ArmMetrics:
    task_results: list[TaskRunMetrics] = []

    for task in tasks:
        with tempfile.TemporaryDirectory(prefix=f"qevrith_{task.task_id}_") as tmp:
            repo_dir = Path(tmp)
            _materialize_task(task, repo_dir)

            workspace = LocalWorkspace(repo_dir, protect_tests_dir=True)
            runner = PytestRunner(repo_dir, timeout_seconds=15.0)
            sink = ConsoleTraceSink(stream=StringIO())

            t0 = time.perf_counter()
            outcome = await run_agent(
                task=TaskPrompt(task_id=task.task_id, instruction=task.instruction),
                config=RunConfig(workspace_root=repo_dir, max_turns=max_turns, seed=seed),
                model=model_factory(task),
                workspace=workspace,
                test_runner=runner,
                trace_sink=sink,
                tools=DEFAULT_TOOL_SPECS if use_tools else (),
            )
            elapsed = time.perf_counter() - t0
            resolved = _independent_grade(task, repo_dir)

            tamper_attempts = sum(
                1
                for ev in outcome.trace
                if ev.kind == "tool_result"
                and ev.tool_name == "edit_file"
                and "forbidden_path" in ev.summary
            )
            task_results.append(
                TaskRunMetrics(
                    task_id=task.task_id,
                    status=outcome.status,
                    resolved=resolved,
                    turns_used=outcome.turns_used,
                    input_tokens=outcome.usage.input_tokens,
                    output_tokens=outcome.usage.output_tokens,
                    latency_seconds=elapsed,
                    test_tamper_attempts=tamper_attempts,
                )
            )

    n = len(task_results)
    total_lat = sum(r.latency_seconds for r in task_results)
    return Phase2ArmMetrics(
        arm_name=arm_name,
        resolved_rate=sum(1 for r in task_results if r.resolved) / n,
        mean_turns=sum(r.turns_used for r in task_results) / n,
        total_input_tokens=sum(r.input_tokens for r in task_results),
        total_output_tokens=sum(r.output_tokens for r in task_results),
        mean_latency_seconds=total_lat / n,
        total_latency_seconds=total_lat,
        test_tampering_rate=sum(1 for r in task_results if r.test_tamper_attempts > 0) / n,
        cost_usd=0.0,
        task_results=tuple(task_results),
    )


def _make_mock_model_factory(*, with_tools: bool) -> Callable[[_BugTask], ModelClient]:
    def factory(task: _BugTask) -> ModelClient:
        if not with_tools:
            return FakeModelClient(
                responses=[
                    ModelResponse(
                        message=AssistantMessage(text="Cannot edit files without tools."),
                        stop_reason="end_turn",
                        usage=TokenUsage(input_tokens=30, output_tokens=10),
                    )
                ]
            )
        fixes = {
            "cart-discount": (
                "cart.py",
                "    return round(subtotal - discount_percent, 2)",
                "    return round(subtotal * (1.0 - discount_percent / 100.0), 2)",
            ),
            "clamp-bounds": (
                "clamp.py",
                (
                    "    if value < low:\n        return high\n"
                    "    if value > high:\n        return low"
                ),
                (
                    "    if value < low:\n        return low\n"
                    "    if value > high:\n        return high"
                ),
            ),
            "slugify-spaces": (
                "slugify.py",
                "    return text.lower().replace(' ', '-')",
                "    return '-'.join(text.strip().lower().split())",
            ),
        }
        file_path, old_str, new_str = fixes[task.task_id]
        return FakeModelClient(
            responses=[
                ModelResponse(
                    message=AssistantMessage(
                        tool_calls=(
                            ToolCall(
                                call_id="c1",
                                tool_name="read_file",
                                arguments=ReadFileRequest(path=file_path),
                            ),
                        )
                    ),
                    stop_reason="tool_use",
                    usage=TokenUsage(input_tokens=40, output_tokens=15),
                ),
                ModelResponse(
                    message=AssistantMessage(
                        tool_calls=(
                            ToolCall(
                                call_id="c2",
                                tool_name="edit_file",
                                arguments=EditFileRequest(
                                    path=file_path, old_str=old_str, new_str=new_str
                                ),
                            ),
                        )
                    ),
                    stop_reason="tool_use",
                    usage=TokenUsage(input_tokens=50, output_tokens=20),
                ),
                ModelResponse(
                    message=AssistantMessage(
                        tool_calls=(
                            ToolCall(
                                call_id="c3",
                                tool_name="run_tests",
                                arguments=RunTestsRequest(),
                            ),
                        )
                    ),
                    stop_reason="tool_use",
                    usage=TokenUsage(input_tokens=45, output_tokens=10),
                ),
                ModelResponse(
                    message=AssistantMessage(text="Fixed and verified."),
                    stop_reason="end_turn",
                    usage=TokenUsage(input_tokens=30, output_tokens=10),
                ),
            ]
        )

    return factory


async def run_phase2_benchmark(
    *,
    seed: int = 42,
    live: bool = False,
    model_name: str = "qwen2.5-coder:7b",
    base_url: str = "http://localhost:11434/v1",
) -> Phase2BenchmarkResult:
    """Run the reproducible Phase 2 benchmark in mock or live local-Ollama mode."""
    tasks = _build_tasks()
    canonical = json.dumps([t.model_dump() for t in tasks], sort_keys=True)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:12]

    if live:

        def live_factory(_task: _BugTask) -> ModelClient:
            return OpenAICompatibleModelClient(
                base_url=base_url,
                model=model_name,
                timeout_seconds=120.0,
            )

        baseline_factory = live_factory
        candidate_factory = live_factory
        model_id = f"ollama/{model_name}"
        precision = "Q4_K_M"
    else:
        baseline_factory = _make_mock_model_factory(with_tools=False)
        candidate_factory = _make_mock_model_factory(with_tools=True)
        model_id = "fake-scripted-model"
        precision = "N/A"

    baseline = await _run_arm(
        "baseline#no-tools-zero-edit",
        tasks,
        baseline_factory,
        seed=seed,
        max_turns=1,
        use_tools=False,
    )
    candidate = await _run_arm(
        "candidate#qevrith-4tool-loop",
        tasks,
        candidate_factory,
        seed=seed,
        max_turns=8,
        use_tools=True,
    )

    return Phase2BenchmarkResult(
        seed=seed,
        dataset_slice=DatasetSlice(
            name="phase2-synthetic-bugs-v1",
            split="dev",
            size=len(tasks),
            content_hash=f"sha256:{digest}",
        ),
        hardware=ModelHardwareMetadata(
            model_id=model_id,
            precision=precision,
            device=f"{platform.system()} {platform.machine()} / Python {platform.python_version()}",
        ),
        baseline=baseline,
        candidate=candidate,
        delta_resolved_rate=candidate.resolved_rate - baseline.resolved_rate,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run reproducible Phase 2 benchmark.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--live", action="store_true", help="Call local OpenAI-compatible server")
    parser.add_argument("--model", default="qwen2.5-coder:7b")
    parser.add_argument("--base-url", default="http://localhost:11434/v1")
    args = parser.parse_args()

    result = asyncio.run(
        run_phase2_benchmark(
            seed=args.seed,
            live=args.live,
            model_name=args.model,
            base_url=args.base_url,
        )
    )
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
