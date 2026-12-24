import ast
from pathlib import Path

from src.adapters import FakeModelClient, FakeTestRunner, InMemoryWorkspace, MemoryTraceSink
from src.core import run_agent
from src.schemas import (
    AssistantMessage,
    EditFileRequest,
    ListFilesRequest,
    ModelRequest,
    ModelResponse,
    ReadFileRequest,
    RunConfig,
    RunTestsRequest,
    RunTestsResult,
    TaskPrompt,
    TokenUsage,
    ToolCall,
    ToolResultMessage,
)


async def test_run_agent_solves_multi_turn_and_traces() -> None:
    ws = InMemoryWorkspace(
        files={
            "cart.py": "def apply_discount(total: int) -> int:\n    return total\n",
            "tests/test_cart.py": "def test_ok() -> None:\n    assert True\n",
        }
    )
    runner = FakeTestRunner(
        results=[RunTestsResult(exit_code=0, passed=True, output="1 passed", duration_seconds=0.05)]
    )
    sink = MemoryTraceSink()
    model = FakeModelClient(
        responses=[
            ModelResponse(
                message=AssistantMessage(
                    tool_calls=(
                        ToolCall(
                            call_id="c1",
                            tool_name="list_files",
                            arguments=ListFilesRequest(path="."),
                        ),
                    )
                ),
                stop_reason="tool_use",
                usage=TokenUsage(input_tokens=10, output_tokens=5),
            ),
            ModelResponse(
                message=AssistantMessage(
                    tool_calls=(
                        ToolCall(
                            call_id="c2",
                            tool_name="read_file",
                            arguments=ReadFileRequest(path="cart.py"),
                        ),
                    )
                ),
                stop_reason="tool_use",
                usage=TokenUsage(input_tokens=20, output_tokens=10),
            ),
            ModelResponse(
                message=AssistantMessage(
                    tool_calls=(
                        ToolCall(
                            call_id="c3",
                            tool_name="edit_file",
                            arguments=EditFileRequest(
                                path="cart.py",
                                old_str="    return total",
                                new_str="    return int(total * 0.9)",
                            ),
                        ),
                    )
                ),
                stop_reason="tool_use",
                usage=TokenUsage(input_tokens=30, output_tokens=15),
            ),
            ModelResponse(
                message=AssistantMessage(
                    tool_calls=(
                        ToolCall(
                            call_id="c4",
                            tool_name="run_tests",
                            arguments=RunTestsRequest(),
                        ),
                    )
                ),
                stop_reason="tool_use",
                usage=TokenUsage(input_tokens=25, output_tokens=10),
            ),
            ModelResponse(
                message=AssistantMessage(text="Fixed discount calculation and tests pass."),
                stop_reason="end_turn",
                usage=TokenUsage(input_tokens=15, output_tokens=8),
            ),
        ]
    )

    outcome = await run_agent(
        task=TaskPrompt(task_id="t1", instruction="Fix discount bug"),
        config=RunConfig(workspace_root=Path(".")),
        model=model,
        workspace=ws,
        test_runner=runner,
        trace_sink=sink,
    )

    assert outcome.status == "completed"
    assert outcome.turns_used == 5
    assert outcome.final_answer == "Fixed discount calculation and tests pass."
    assert outcome.usage == TokenUsage(input_tokens=100, output_tokens=48)
    assert "0.9" in ws.read_file(ReadFileRequest(path="cart.py")).content
    assert [e.kind for e in sink.events].count("tool_call") == 4
    assert sink.events[-1].kind == "stop"


async def test_run_agent_recovers_from_tool_execution_error() -> None:
    ws = InMemoryWorkspace(files={"cart.py": "x = 1\n"})
    runner = FakeTestRunner(results=[])
    sink = MemoryTraceSink()
    model = FakeModelClient(
        responses=[
            ModelResponse(
                message=AssistantMessage(
                    tool_calls=(
                        ToolCall(
                            call_id="c1",
                            tool_name="edit_file",
                            arguments=EditFileRequest(
                                path="cart.py", old_str="missing", new_str="x = 2"
                            ),
                        ),
                    )
                ),
                stop_reason="tool_use",
            ),
            ModelResponse(
                message=AssistantMessage(
                    tool_calls=(
                        ToolCall(
                            call_id="c2",
                            tool_name="edit_file",
                            arguments=EditFileRequest(
                                path="cart.py", old_str="x = 1", new_str="x = 2"
                            ),
                        ),
                    )
                ),
                stop_reason="tool_use",
            ),
            ModelResponse(
                message=AssistantMessage(text="Recovered and updated cart.py."),
                stop_reason="end_turn",
            ),
        ]
    )

    outcome = await run_agent(
        task=TaskPrompt(task_id="t2", instruction="Update x"),
        config=RunConfig(workspace_root=Path(".")),
        model=model,
        workspace=ws,
        test_runner=runner,
        trace_sink=sink,
    )

    assert outcome.status == "completed"
    assert outcome.turns_used == 3
    first_tool_msg = model.requests[1].messages[2]
    assert isinstance(first_tool_msg, ToolResultMessage)
    assert first_tool_msg.results[0].ok is False
    assert first_tool_msg.results[0].error_code == "no_match"
    assert ws.read_file(ReadFileRequest(path="cart.py")).content == "x = 2\n"


async def test_run_agent_hits_max_turns() -> None:
    ws = InMemoryWorkspace(files={"cart.py": "x = 1\n"})
    runner = FakeTestRunner(results=[])
    sink = MemoryTraceSink()

    def endless_handler(_req: ModelRequest) -> ModelResponse:
        return ModelResponse(
            message=AssistantMessage(
                tool_calls=(
                    ToolCall(
                        call_id="c1",
                        tool_name="read_file",
                        arguments=ReadFileRequest(path="cart.py"),
                    ),
                )
            ),
            stop_reason="tool_use",
            usage=TokenUsage(input_tokens=5, output_tokens=2),
        )

    model = FakeModelClient(handler=endless_handler)
    outcome = await run_agent(
        task=TaskPrompt(task_id="t3", instruction="Loop forever"),
        config=RunConfig(workspace_root=Path("."), max_turns=3, max_repeated_calls=10),
        model=model,
        workspace=ws,
        test_runner=runner,
        trace_sink=sink,
    )

    assert outcome.status == "max_turns_reached"
    assert outcome.turns_used == 3
    assert outcome.usage == TokenUsage(input_tokens=15, output_tokens=6)
    assert outcome.trace[-1].kind == "stop"


async def test_run_agent_handles_model_client_error() -> None:
    ws = InMemoryWorkspace(files={"cart.py": "x = 1\n"})
    runner = FakeTestRunner(results=[])
    sink = MemoryTraceSink()

    def failing_handler(_req: ModelRequest) -> ModelResponse:
        raise RuntimeError("provider unavailable")

    model = FakeModelClient(handler=failing_handler)
    outcome = await run_agent(
        task=TaskPrompt(task_id="t4", instruction="Fail"),
        config=RunConfig(workspace_root=Path(".")),
        model=model,
        workspace=ws,
        test_runner=runner,
        trace_sink=sink,
    )

    assert outcome.status == "error"
    assert "provider unavailable" in outcome.final_answer
    assert outcome.trace[-1].kind == "stop"


def test_core_module_has_no_io_imports() -> None:
    forbidden = {"os", "subprocess", "httpx", "urllib", "socket", "shutil"}
    core_dir = Path("src/core")
    for py_file in core_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in forbidden, (
                        f"forbidden import {alias.name} in {py_file}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module is not None:
                assert node.module.split(".")[0] not in forbidden, (
                    f"forbidden import {node.module} in {py_file}"
                )
