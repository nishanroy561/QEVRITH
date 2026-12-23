from pathlib import Path

import pytest
from pydantic import ValidationError
from src.adapters import (
    FakeModelClient,
    FakeTestRunner,
    InMemoryWorkspace,
    MemoryTraceSink,
    ModelClient,
    TestRunner,
    TraceSink,
    Workspace,
)
from src.schemas import (
    AssistantMessage,
    BaselineComparison,
    DatasetSlice,
    EditFileRequest,
    EvalProvenance,
    EvalReport,
    EvalTaskResult,
    ListFilesRequest,
    ListFilesResult,
    ModelHardwareMetadata,
    ModelRequest,
    ModelResponse,
    ReadFileRequest,
    ReadFileResult,
    RunTestsRequest,
    RunTestsResult,
    TokenUsage,
    ToolCall,
    ToolResult,
    TraceEvent,
    UserMessage,
)


def test_edit_file_request_rejects_noop() -> None:
    with pytest.raises(ValidationError):
        EditFileRequest(path="cart.py", old_str="x = 1", new_str="x = 1")


def test_tool_call_enforces_matching_arguments() -> None:
    valid = ToolCall(
        call_id="c1",
        tool_name="read_file",
        arguments=ReadFileRequest(path="cart.py"),
    )
    assert valid.tool_name == "read_file"

    with pytest.raises(ValidationError):
        ToolCall(
            call_id="c2",
            tool_name="read_file",
            arguments=ListFilesRequest(path="."),
        )


def test_tool_result_consistency() -> None:
    ok_result = ToolResult(
        call_id="c1",
        tool_name="read_file",
        ok=True,
        payload=ReadFileResult(path="cart.py", content="total = 10", line_count=1),
    )
    assert ok_result.ok is True

    with pytest.raises(ValidationError):
        ToolResult(
            call_id="c1",
            tool_name="read_file",
            ok=True,
            payload=ListFilesResult(entries=("cart.py",)),
        )

    with pytest.raises(ValidationError):
        ToolResult(call_id="c1", tool_name="read_file", ok=False)


def test_eval_task_result_and_report_provenance() -> None:
    with pytest.raises(ValidationError):
        EvalTaskResult(
            task_id="cart-discount",
            resolved=True,
            fail_to_pass_ok=True,
            pass_to_pass_ok=False,
            turns_used=3,
            hit_max_turns=False,
            usage=TokenUsage(input_tokens=100, output_tokens=50),
            duration_seconds=0.4,
        )

    with pytest.raises(ValidationError):
        EvalTaskResult(
            task_id="cart-discount",
            resolved=True,
            fail_to_pass_ok=True,
            pass_to_pass_ok=True,
            turns_used=3,
            hit_max_turns=False,
            edit_attempts=1,
            edit_successes=2,
            usage=TokenUsage(input_tokens=100, output_tokens=50),
            duration_seconds=0.4,
        )

    report = EvalReport(
        provenance=EvalProvenance(
            seed=42,
            dataset_slice=DatasetSlice(
                name="synthetic-cart",
                split="dev",
                size=1,
                content_hash="sha256:abc123",
            ),
            model_hardware=ModelHardwareMetadata(
                model_id="fake-model",
                precision="fp16",
                device="cpu",
            ),
            baseline=BaselineComparison(
                baseline_name="zero-edit-baseline",
                baseline_resolved_rate=0.0,
                delta_resolved_rate=1.0,
            ),
        ),
        results=(
            EvalTaskResult(
                task_id="cart-discount",
                resolved=True,
                fail_to_pass_ok=True,
                pass_to_pass_ok=True,
                turns_used=2,
                hit_max_turns=False,
                edit_attempts=1,
                edit_successes=1,
                usage=TokenUsage(input_tokens=120, output_tokens=40),
                duration_seconds=0.25,
            ),
        ),
        resolved_rate=1.0,
        mean_turns=2.0,
        total_usage=TokenUsage(input_tokens=120, output_tokens=40),
    )
    assert report.provenance.seed == 42

    with pytest.raises(ValidationError):
        EvalReport.model_validate({**report.model_dump(), "unexpected_field": 123})


async def test_fake_adapters_satisfy_protocols() -> None:
    model: ModelClient = FakeModelClient(
        responses=[
            ModelResponse(
                message=AssistantMessage(text="done"),
                stop_reason="end_turn",
                usage=TokenUsage(input_tokens=10, output_tokens=5),
            )
        ]
    )
    workspace: Workspace = InMemoryWorkspace(files={"cart.py": "x = 1\n"})
    runner: TestRunner = FakeTestRunner(
        results=[RunTestsResult(exit_code=0, passed=True, output="1 passed", duration_seconds=0.1)]
    )
    sink: TraceSink = MemoryTraceSink()

    resp = await model.complete(
        ModelRequest(system_prompt="sys", messages=(UserMessage(content="fix bug"),))
    )
    entries = workspace.list_files(ListFilesRequest(path=str(Path("."))))
    test_res = runner.run_tests(RunTestsRequest())
    sink.emit(TraceEvent(turn=1, kind="stop", summary=resp.message.text))

    assert resp.stop_reason == "end_turn"
    assert entries.entries == ("cart.py",)
    assert test_res.passed is True
