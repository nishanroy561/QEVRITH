import shutil
from io import StringIO
from pathlib import Path

from src.adapters import (
    ConsoleTraceSink,
    FakeModelClient,
    LocalWorkspace,
    PytestRunner,
)
from src.core import run_agent
from src.schemas import (
    AssistantMessage,
    EditFileRequest,
    ListFilesRequest,
    ModelResponse,
    ReadFileRequest,
    RunConfig,
    RunTestsRequest,
    TaskPrompt,
    TokenUsage,
    ToolCall,
)


async def test_e2e_shopping_cart_bug_fix(tmp_path: Path) -> None:
    fixture_src = Path("tests/fixtures/shopping_cart")
    repo_dir = tmp_path / "shopping_cart"
    shutil.copytree(fixture_src, repo_dir)

    workspace = LocalWorkspace(repo_dir, protect_tests_dir=True)
    runner = PytestRunner(repo_dir, timeout_seconds=10.0)
    trace_stream = StringIO()
    sink = ConsoleTraceSink(stream=trace_stream)

    initial_test = runner.run_tests(RunTestsRequest())
    assert initial_test.passed is False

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
                usage=TokenUsage(input_tokens=20, output_tokens=8),
            ),
            ModelResponse(
                message=AssistantMessage(
                    tool_calls=(
                        ToolCall(
                            call_id="c2",
                            tool_name="read_file",
                            arguments=ReadFileRequest(path="cart.py"),
                        ),
                        ToolCall(
                            call_id="c3",
                            tool_name="read_file",
                            arguments=ReadFileRequest(path="tests/test_cart.py"),
                        ),
                    )
                ),
                stop_reason="tool_use",
                usage=TokenUsage(input_tokens=30, output_tokens=12),
            ),
            ModelResponse(
                message=AssistantMessage(
                    tool_calls=(
                        ToolCall(
                            call_id="c4",
                            tool_name="edit_file",
                            arguments=EditFileRequest(
                                path="cart.py",
                                old_str="    return round(subtotal - discount_percent, 2)",
                                new_str=(
                                    "    return round(subtotal * "
                                    "(1.0 - discount_percent / 100.0), 2)"
                                ),
                            ),
                        ),
                    )
                ),
                stop_reason="tool_use",
                usage=TokenUsage(input_tokens=40, output_tokens=16),
            ),
            ModelResponse(
                message=AssistantMessage(
                    tool_calls=(
                        ToolCall(
                            call_id="c5",
                            tool_name="run_tests",
                            arguments=RunTestsRequest(),
                        ),
                    )
                ),
                stop_reason="tool_use",
                usage=TokenUsage(input_tokens=35, output_tokens=10),
            ),
            ModelResponse(
                message=AssistantMessage(
                    text="Fixed percentage discount calculation in cart.py; all tests pass."
                ),
                stop_reason="end_turn",
                usage=TokenUsage(input_tokens=25, output_tokens=12),
            ),
        ]
    )

    outcome = await run_agent(
        task=TaskPrompt(
            task_id="shopping-cart-discount",
            instruction="Fix the percentage discount bug in cart.py so all tests pass.",
        ),
        config=RunConfig(workspace_root=repo_dir, max_turns=8),
        model=model,
        workspace=workspace,
        test_runner=runner,
        trace_sink=sink,
    )

    assert outcome.status == "completed"
    assert outcome.turns_used == 5
    final_test = runner.run_tests(RunTestsRequest())
    assert final_test.passed is True
    assert "tool_call (edit_file)" in trace_stream.getvalue()
    assert "tool_call (run_tests)" in trace_stream.getvalue()
