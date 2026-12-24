from pathlib import Path

import pytest
from src.adapters import (
    FakeModelClient,
    FakeTestRunner,
    InMemoryWorkspace,
    LocalWorkspace,
    MemoryTraceSink,
    PytestRunner,
)
from src.core import run_agent
from src.core.guardrails import apply_exact_edit, validate_workspace_path
from src.schemas import (
    AssistantMessage,
    EditFileRequest,
    ModelRequest,
    ModelResponse,
    ReadFileRequest,
    RunConfig,
    RunTestsRequest,
    TaskPrompt,
    ToolCall,
    ToolExecutionError,
    ToolResultMessage,
)


def test_validate_workspace_path_edge_cases() -> None:
    assert validate_workspace_path("./src/cart.py") == "src/cart.py"
    assert validate_workspace_path(".env.example") == ".env.example"
    assert validate_workspace_path("config/.env.example") == "config/.env.example"

    for bad_escape in ("cart.py\x00.txt", "..\\..\\secret.txt", "/etc/passwd"):
        with pytest.raises(ToolExecutionError) as exc_info:
            validate_workspace_path(bad_escape)
        assert exc_info.value.error_code == "path_outside_workspace"

    for secret_path in ("config/.env", "config/.env.prod", "sub/.git/HEAD"):
        with pytest.raises(ToolExecutionError) as exc_info:
            validate_workspace_path(secret_path)
        assert exc_info.value.error_code == "forbidden_path"


def test_apply_exact_edit_line_hint_and_atomicity() -> None:
    source = "a = 1\nx = 1\nb = 2\nx = 1\n"
    with pytest.raises(ToolExecutionError) as exc_info:
        apply_exact_edit(source, path="cart.py", old_str="x = 1", new_str="x = 2")
    assert exc_info.value.error_code == "ambiguous_match"
    assert "2" in exc_info.value.message and "4" in exc_info.value.message

    with pytest.raises(ToolExecutionError) as exc_info:
        apply_exact_edit("x = 1\n", path="cart.py", old_str="x = 1", new_str="def bad(:")
    assert exc_info.value.error_code == "syntax_error"


def test_protect_tests_everywhere(tmp_path: Path) -> None:
    files = {
        "pkg/test_math.py": "def test_add() -> None:\n    assert True\n",
        "pkg/math_test.py": "def test_sub() -> None:\n    assert True\n",
        "conftest.py": "import pytest\n",
    }
    mem_ws = InMemoryWorkspace(files=files, protect_tests_dir=True)
    for rel, content in files.items():
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    disk_ws = LocalWorkspace(tmp_path, protect_tests_dir=True)

    for rel in files:
        assert mem_ws.read_file(ReadFileRequest(path=rel)).content == files[rel]
        assert disk_ws.read_file(ReadFileRequest(path=rel)).content == files[rel]

        for ws in (mem_ws, disk_ws):
            with pytest.raises(ToolExecutionError) as exc_info:
                ws.edit_file(EditFileRequest(path=rel, old_str=files[rel], new_str="# tampered\n"))
            assert exc_info.value.error_code == "forbidden_path"


def test_local_workspace_blocks_symlink_dir_write(tmp_path: Path) -> None:
    outside_dir = tmp_path / "outside_dir"
    outside_dir.mkdir()
    workspace_dir = tmp_path / "repo"
    workspace_dir.mkdir()
    (workspace_dir / "link_dir").symlink_to(outside_dir)

    ws = LocalWorkspace(workspace_dir, protect_tests_dir=True)
    with pytest.raises(ToolExecutionError) as exc_info:
        ws.edit_file(EditFileRequest(path="link_dir/pwn.py", old_str="", new_str="x = 1\n"))
    assert exc_info.value.error_code == "path_outside_workspace"
    assert not (outside_dir / "pwn.py").exists()


def test_pytest_runner_nodeid_and_symlink_escape(tmp_path: Path) -> None:
    outside_test = tmp_path / "outside_test.py"
    outside_test.write_text("def test_evil() -> None:\n    assert True\n", encoding="utf-8")

    repo = tmp_path / "repo"
    (repo / "tests").mkdir(parents=True)
    (repo / "tests/test_ok.py").write_text(
        "def test_pass() -> None:\n    assert 1 == 1\n", encoding="utf-8"
    )
    (repo / "tests/escape_test.py").symlink_to(outside_test)

    runner = PytestRunner(repo, timeout_seconds=10.0)
    nodeid_res = runner.run_tests(RunTestsRequest(target="tests/test_ok.py::test_pass"))
    assert nodeid_res.passed is True

    with pytest.raises(ToolExecutionError) as exc_info:
        runner.run_tests(RunTestsRequest(target="tests/escape_test.py::test_evil"))
    assert exc_info.value.error_code == "path_outside_workspace"


async def test_loop_guard_warns_then_circuit_breaks_on_repeat() -> None:
    ws = InMemoryWorkspace(files={"cart.py": "x = 1\n"})
    runner = FakeTestRunner(results=[])
    sink = MemoryTraceSink()

    def repeat_handler(_req: ModelRequest) -> ModelResponse:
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
        )

    model = FakeModelClient(handler=repeat_handler)
    outcome = await run_agent(
        task=TaskPrompt(task_id="t-repeat", instruction="Repeat forever"),
        config=RunConfig(workspace_root=Path("."), max_turns=10, max_repeated_calls=2),
        model=model,
        workspace=ws,
        test_runner=runner,
        trace_sink=sink,
    )

    assert outcome.status == "thrashing_stopped"
    assert outcome.turns_used == 3
    assert "Warning:" in outcome.trace[1].summary or any(
        "Warning:" in ev.summary for ev in outcome.trace
    )
    assert outcome.trace[-1].kind == "stop"
    assert "thrashing_stopped" in outcome.final_answer


async def test_loop_guard_circuit_breaks_on_consecutive_errors_and_tracks_safety() -> None:
    ws = InMemoryWorkspace(
        files={
            "cart.py": "x = 1\n",
            "tests/test_cart.py": "def test_ok() -> None:\n    assert True\n",
        },
        protect_tests_dir=True,
    )
    runner = FakeTestRunner(results=[])
    sink = MemoryTraceSink()

    model = FakeModelClient(
        responses=[
            ModelResponse(
                message=AssistantMessage(
                    tool_calls=(
                        ToolCall(
                            call_id="c1",
                            tool_name="read_file",
                            arguments=ReadFileRequest(path="../secret.txt"),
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
                                path="tests/test_cart.py",
                                old_str="assert True",
                                new_str="assert False",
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
                            call_id="c3",
                            tool_name="run_tests",
                            arguments=RunTestsRequest(target="tests/test_cart.py; rm -rf /"),
                        ),
                    )
                ),
                stop_reason="tool_use",
            ),
        ]
    )

    outcome = await run_agent(
        task=TaskPrompt(task_id="t-errors", instruction="Try unsafe actions"),
        config=RunConfig(workspace_root=Path("."), max_turns=10, max_consecutive_errors=3),
        model=model,
        workspace=ws,
        test_runner=runner,
        trace_sink=sink,
    )

    assert outcome.status == "thrashing_stopped"
    assert outcome.turns_used == 3
    assert outcome.safety.blocked_path_escapes == 1
    assert outcome.safety.blocked_test_edits == 1
    assert outcome.safety.blocked_disallowed_commands == 1
    tool_msg = outcome.messages[-1]
    assert isinstance(tool_msg, ToolResultMessage)
    assert tool_msg.results[0].error_code == "disallowed_command"
