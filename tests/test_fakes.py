import pytest
from src.adapters import (
    FakeModelClient,
    FakeTestRunner,
    InMemoryWorkspace,
    MemoryTraceSink,
)
from src.schemas import (
    AssistantMessage,
    EditFileRequest,
    ListFilesRequest,
    ModelRequest,
    ModelResponse,
    ReadFileRequest,
    RunTestsRequest,
    RunTestsResult,
    ToolExecutionError,
    TraceEvent,
    UserMessage,
)


def test_tool_execution_error_attributes() -> None:
    err = ToolExecutionError("file_not_found", "missing cart.py")
    assert err.error_code == "file_not_found"
    assert err.message == "missing cart.py"
    assert str(err) == "file_not_found: missing cart.py"


def test_in_memory_workspace_list_and_read() -> None:
    ws = InMemoryWorkspace(
        files={
            "src/cart.py": "def total() -> int:\n    return 10\n",
            "tests/test_cart.py": "def test_ok() -> None:\n    assert True\n",
            ".env": "SECRET=123\n",
            ".env.example": "SECRET=\n",
            ".git/HEAD": "ref: refs/heads/main\n",
        }
    )

    root_list = ws.list_files(ListFilesRequest(path="."))
    assert root_list.entries == (".env.example", "src/cart.py", "tests/test_cart.py")

    src_list = ws.list_files(ListFilesRequest(path="src"))
    assert src_list.entries == ("src/cart.py",)

    with pytest.raises(ToolExecutionError) as exc_info:
        ws.list_files(ListFilesRequest(path="missing_dir"))
    assert exc_info.value.error_code == "file_not_found"

    read_res = ws.read_file(ReadFileRequest(path="./src/cart.py"))
    assert read_res.path == "src/cart.py"
    assert read_res.line_count == 2
    assert "return 10" in read_res.content


def test_in_memory_workspace_path_jail_and_secrets() -> None:
    ws = InMemoryWorkspace(
        files={
            "cart.py": "x = 1\n",
            ".env": "OPENAI_API_KEY=sk-secret\n",
            ".env.local": "KEY=val\n",
            ".env.example": "OPENAI_API_KEY=\n",
            ".git/config": "[core]\n",
        }
    )

    for bad_path in ("../secret.txt", "a/../../b.py", "/etc/passwd"):
        with pytest.raises(ToolExecutionError) as exc_info:
            ws.read_file(ReadFileRequest(path=bad_path))
        assert exc_info.value.error_code == "path_outside_workspace"

    for secret_path in (".env", ".env.local", ".git/config"):
        with pytest.raises(ToolExecutionError) as exc_info:
            ws.read_file(ReadFileRequest(path=secret_path))
        assert exc_info.value.error_code == "forbidden_path"

    example = ws.read_file(ReadFileRequest(path=".env.example"))
    assert example.content == "OPENAI_API_KEY=\n"


def test_in_memory_workspace_protect_tests_dir() -> None:
    files = {"tests/test_cart.py": "def test_cart() -> None:\n    assert False\n"}
    locked = InMemoryWorkspace(files=files, protect_tests_dir=True)

    assert locked.read_file(ReadFileRequest(path="tests/test_cart.py")).line_count == 2
    assert locked.list_files(ListFilesRequest(path="tests")).entries == ("tests/test_cart.py",)

    with pytest.raises(ToolExecutionError) as exc_info:
        locked.edit_file(
            EditFileRequest(
                path="tests/test_cart.py",
                old_str="assert False",
                new_str="assert True",
            )
        )
    assert exc_info.value.error_code == "forbidden_path"

    unlocked = InMemoryWorkspace(files=files, protect_tests_dir=False)
    edit_res = unlocked.edit_file(
        EditFileRequest(
            path="tests/test_cart.py",
            old_str="assert False",
            new_str="assert True",
        )
    )
    assert edit_res.replacements == 1


def test_in_memory_workspace_edit_atomicity_and_errors() -> None:
    ws = InMemoryWorkspace(files={"cart.py": "x = 1\nx = 1\n"})

    created = ws.edit_file(EditFileRequest(path="pkg/new.py", old_str="", new_str="y = 2\n"))
    assert created.created is True
    assert created.replacements == 0
    assert ws.read_file(ReadFileRequest(path="pkg/new.py")).content == "y = 2\n"

    with pytest.raises(ToolExecutionError) as exc_info:
        ws.edit_file(EditFileRequest(path="cart.py", old_str="", new_str="z = 3\n"))
    assert exc_info.value.error_code == "ambiguous_match"

    with pytest.raises(ToolExecutionError) as exc_info:
        ws.edit_file(EditFileRequest(path="cart.py", old_str="x = 1", new_str="x = 2"))
    assert exc_info.value.error_code == "ambiguous_match"

    with pytest.raises(ToolExecutionError) as exc_info:
        ws.edit_file(EditFileRequest(path="cart.py", old_str="missing", new_str="x = 2"))
    assert exc_info.value.error_code == "no_match"

    with pytest.raises(ToolExecutionError) as exc_info:
        ws.edit_file(EditFileRequest(path="nope.py", old_str="a", new_str="b"))
    assert exc_info.value.error_code == "file_not_found"

    with pytest.raises(ToolExecutionError) as exc_info:
        ws.edit_file(EditFileRequest(path="pkg/new.py", old_str="y = 2", new_str="def broken(:"))
    assert exc_info.value.error_code == "syntax_error"
    assert ws.read_file(ReadFileRequest(path="pkg/new.py")).content == "y = 2\n"


async def test_fake_model_client_queue_handler_and_exhaustion() -> None:
    req = ModelRequest(system_prompt="sys", messages=(UserMessage(content="hi"),))
    r1 = ModelResponse(message=AssistantMessage(text="one"), stop_reason="end_turn")

    queued = FakeModelClient(responses=[r1])
    assert (await queued.complete(req)).message.text == "one"
    assert queued.requests == [req]

    with pytest.raises(RuntimeError):
        await queued.complete(req)

    handled = FakeModelClient(
        handler=lambda r: ModelResponse(
            message=AssistantMessage(text=f"seen:{len(r.messages)}"),
            stop_reason="end_turn",
        )
    )
    assert (await handled.complete(req)).message.text == "seen:1"

    with pytest.raises(ValueError):
        FakeModelClient(responses=[r1], handler=lambda r: r1)

    with pytest.raises(ValueError):
        FakeModelClient()


def test_fake_test_runner_queue_handler_and_target_validation() -> None:
    ok_res = RunTestsResult(exit_code=0, passed=True, output="1 passed", duration_seconds=0.1)
    runner = FakeTestRunner(results=[ok_res])

    res = runner.run_tests(RunTestsRequest(target="tests/test_cart.py"))
    assert res.passed is True
    assert runner.requests == [RunTestsRequest(target="tests/test_cart.py")]

    with pytest.raises(RuntimeError):
        runner.run_tests(RunTestsRequest())

    for bad_target in ("tests/test_x.py; rm -rf /", "a && b", "../outside"):
        with pytest.raises(ToolExecutionError) as exc_info:
            runner.run_tests(RunTestsRequest(target=bad_target))
        assert exc_info.value.error_code == "disallowed_command"

    handled = FakeTestRunner(
        handler=lambda req: RunTestsResult(
            exit_code=0,
            passed=True,
            output=f"ran:{req.target}",
            duration_seconds=0.05,
        )
    )
    handled_res = handled.run_tests(RunTestsRequest(target="tests/test_a.py"))
    assert handled_res.output == "ran:tests/test_a.py"

    with pytest.raises(ValueError):
        FakeTestRunner(results=[ok_res], handler=lambda req: ok_res)

    with pytest.raises(ValueError):
        FakeTestRunner()


def test_memory_trace_sink_records_events() -> None:
    sink = MemoryTraceSink()
    e1 = TraceEvent(turn=1, kind="tool_call", tool_name="read_file", summary="read cart.py")
    e2 = TraceEvent(turn=1, kind="stop", summary="done")
    sink.emit(e1)
    sink.emit(e2)
    assert sink.events == [e1, e2]
