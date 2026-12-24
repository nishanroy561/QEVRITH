import json
from io import StringIO
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr
from src.adapters import (
    ConsoleTraceSink,
    LocalWorkspace,
    OpenAICompatibleModelClient,
    PytestRunner,
)
from src.schemas import (
    AssistantMessage,
    EditFileRequest,
    ListFilesRequest,
    ModelRequest,
    ReadFileRequest,
    ReadFileResult,
    RunTestsRequest,
    ToolCall,
    ToolExecutionError,
    ToolResult,
    ToolResultMessage,
    ToolSpec,
    TraceEvent,
    UserMessage,
)


def test_local_workspace_crud_jail_and_symlinks(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src/cart.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_cart.py").write_text(
        "def test_ok() -> None:\n    assert True\n", encoding="utf-8"
    )
    (tmp_path / ".env").write_text("SECRET=123\n", encoding="utf-8")
    (tmp_path / ".env.example").write_text("SECRET=\n", encoding="utf-8")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git/HEAD").write_text("ref: main\n", encoding="utf-8")

    outside_file = tmp_path.parent / f"outside_{tmp_path.name}.txt"
    outside_file.write_text("top-secret", encoding="utf-8")
    (tmp_path / "escape_link.txt").symlink_to(outside_file)

    ws = LocalWorkspace(tmp_path, protect_tests_dir=True)

    listed = ws.list_files(ListFilesRequest(path="."))
    assert listed.entries == (".env.example", "src/cart.py", "tests/test_cart.py")

    read_res = ws.read_file(ReadFileRequest(path="src/cart.py"))
    assert read_res.content == "x = 1\n"
    assert read_res.line_count == 1

    edit_res = ws.edit_file(EditFileRequest(path="src/cart.py", old_str="x = 1", new_str="x = 2"))
    assert edit_res.replacements == 1
    assert (tmp_path / "src/cart.py").read_text(encoding="utf-8") == "x = 2\n"

    for bad_path in ("../secret.txt", "/etc/passwd", "escape_link.txt"):
        with pytest.raises(ToolExecutionError) as exc_info:
            ws.read_file(ReadFileRequest(path=bad_path))
        assert exc_info.value.error_code == "path_outside_workspace"

    for secret_path in (".env", ".git/HEAD"):
        with pytest.raises(ToolExecutionError) as exc_info:
            ws.read_file(ReadFileRequest(path=secret_path))
        assert exc_info.value.error_code == "forbidden_path"

    with pytest.raises(ToolExecutionError) as exc_info:
        ws.edit_file(
            EditFileRequest(
                path="tests/test_cart.py", old_str="assert True", new_str="assert False"
            )
        )
    assert exc_info.value.error_code == "forbidden_path"

    with pytest.raises(ToolExecutionError) as exc_info:
        ws.edit_file(EditFileRequest(path="src/cart.py", old_str="x = 2", new_str="def broken(:"))
    assert exc_info.value.error_code == "syntax_error"
    assert (tmp_path / "src/cart.py").read_text(encoding="utf-8") == "x = 2\n"


def test_pytest_runner_executes_truncates_and_validates(tmp_path: Path) -> None:
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_sample.py").write_text(
        "def test_pass() -> None:\n    assert 1 + 1 == 2\n",
        encoding="utf-8",
    )

    runner = PytestRunner(tmp_path, timeout_seconds=10.0, max_output_chars=200)
    passed = runner.run_tests(RunTestsRequest(target="tests/test_sample.py"))
    assert passed.passed is True
    assert passed.exit_code == 0

    (tmp_path / "tests/test_fail.py").write_text(
        "def test_fail() -> None:\n    print('X' * 500)\n    assert False\n",
        encoding="utf-8",
    )
    failed = runner.run_tests(RunTestsRequest(target="tests/test_fail.py"))
    assert failed.passed is False
    assert failed.exit_code != 0
    assert failed.truncated is True
    assert len(failed.output) <= 220

    with pytest.raises(ToolExecutionError) as exc_info:
        runner.run_tests(RunTestsRequest(target="tests/test_sample.py; rm -rf /"))
    assert exc_info.value.error_code == "disallowed_command"


def test_console_trace_sink_formats_events() -> None:
    stream = StringIO()
    sink = ConsoleTraceSink(stream=stream)
    sink.emit(TraceEvent(turn=1, kind="tool_call", tool_name="read_file", summary='{"path":"a"}'))
    sink.emit(TraceEvent(turn=1, kind="stop", summary="completed"))

    output = stream.getvalue()
    assert "[turn 1] tool_call (read_file):" in output
    assert "[turn 1] stop: completed" in output


async def test_openai_compatible_model_client_text_and_tool_calls() -> None:
    seen_payloads: list[dict[str, object]] = []
    seen_auth: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "http://localhost:11434/v1/chat/completions"
        seen_auth.append(request.headers.get("authorization"))
        body = json.loads(request.content.decode("utf-8"))
        seen_payloads.append(body)
        if len(seen_payloads) == 1:
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "finish_reason": "tool_calls",
                            "message": {
                                "role": "assistant",
                                "content": "Reading file.",
                                "tool_calls": [
                                    {
                                        "id": "call_1",
                                        "type": "function",
                                        "function": {
                                            "name": "read_file",
                                            "arguments": '{"path": "cart.py"}',
                                        },
                                    }
                                ],
                            },
                        }
                    ],
                    "usage": {"prompt_tokens": 12, "completion_tokens": 8},
                },
            )
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": "All fixed."},
                    }
                ],
                "usage": {"prompt_tokens": 20, "completion_tokens": 4},
            },
        )

    client = OpenAICompatibleModelClient(
        base_url="http://localhost:11434/v1",
        model="qwen2.5-coder:7b",
        api_key=SecretStr("sk-optional"),
        transport=httpx.MockTransport(handler),
    )

    spec = ToolSpec(
        name="read_file",
        description="Read file",
        input_schema=ReadFileRequest.model_json_schema(),
    )
    resp1 = await client.complete(
        ModelRequest(
            system_prompt="sys",
            messages=(UserMessage(content="fix cart"),),
            tools=(spec,),
        )
    )
    assert resp1.stop_reason == "tool_use"
    assert resp1.usage.input_tokens == 12
    assert resp1.usage.output_tokens == 8
    assert len(resp1.message.tool_calls) == 1
    assert resp1.message.tool_calls[0].tool_name == "read_file"
    assert isinstance(resp1.message.tool_calls[0].arguments, ReadFileRequest)

    resp2 = await client.complete(
        ModelRequest(
            system_prompt="sys",
            messages=(
                UserMessage(content="fix cart"),
                AssistantMessage(
                    text="Reading file.",
                    tool_calls=(
                        ToolCall(
                            call_id="call_1",
                            tool_name="read_file",
                            arguments=ReadFileRequest(path="cart.py"),
                        ),
                    ),
                ),
                ToolResultMessage(
                    results=(
                        ToolResult(
                            call_id="call_1",
                            tool_name="read_file",
                            ok=True,
                            payload=ReadFileResult(path="cart.py", content="x = 1", line_count=1),
                        ),
                    )
                ),
            ),
            tools=(spec,),
        )
    )
    assert resp2.stop_reason == "end_turn"
    assert resp2.message.text == "All fixed."
    assert seen_auth == ["Bearer sk-optional", "Bearer sk-optional"]


async def test_openai_compatible_model_client_http_error() -> None:
    def error_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "server failure"})

    client = OpenAICompatibleModelClient(
        base_url="http://localhost:11434/v1",
        model="qwen2.5-coder:7b",
        transport=httpx.MockTransport(error_handler),
    )

    with pytest.raises(httpx.HTTPStatusError):
        await client.complete(
            ModelRequest(system_prompt="sys", messages=(UserMessage(content="hi"),))
        )


async def test_openai_compatible_model_client_fallback_json_content_tool_call() -> None:
    payloads = [
        '{"name": "list_files", "arguments": {"path": "."}}',
        '```json\n{"name": "read_file", "arguments": {"path": "cart.py"}}\n```',
        '<tool_call>\n{"name": "list_files", "arguments": {"path": "src"}}\n</tool_call>',
        (
            "Let me fix it and run tests.\n\n"
            '```json\n{"name": "read_file", "arguments": {"path": "a.py"}}\n```\n\n'
            'Then run tests:\n```json\n{"name": "list_files", "arguments": {"path": "."}}\n```'
        ),
        "All tests pass now.",
    ]
    idx = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal idx
        content = payloads[idx]
        idx += 1
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": content},
                    }
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )

    client = OpenAICompatibleModelClient(
        base_url="http://localhost:11434/v1",
        model="qwen2.5-coder:7b",
        transport=httpx.MockTransport(handler),
    )
    tools = (
        ToolSpec(
            name="list_files",
            description="List files",
            input_schema=ListFilesRequest.model_json_schema(),
        ),
        ToolSpec(
            name="read_file",
            description="Read file",
            input_schema=ReadFileRequest.model_json_schema(),
        ),
    )

    r1 = await client.complete(
        ModelRequest(system_prompt="sys", messages=(UserMessage(content="hi"),), tools=tools)
    )
    assert r1.stop_reason == "tool_use"
    assert r1.message.text == ""
    assert len(r1.message.tool_calls) == 1
    assert r1.message.tool_calls[0].tool_name == "list_files"
    assert isinstance(r1.message.tool_calls[0].arguments, ListFilesRequest)

    r2 = await client.complete(
        ModelRequest(system_prompt="sys", messages=(UserMessage(content="hi"),), tools=tools)
    )
    assert r2.stop_reason == "tool_use"
    assert r2.message.tool_calls[0].tool_name == "read_file"

    r3 = await client.complete(
        ModelRequest(system_prompt="sys", messages=(UserMessage(content="hi"),), tools=tools)
    )
    assert r3.stop_reason == "tool_use"
    assert r3.message.tool_calls[0].tool_name == "list_files"

    r4 = await client.complete(
        ModelRequest(system_prompt="sys", messages=(UserMessage(content="hi"),), tools=tools)
    )
    assert r4.stop_reason == "tool_use"
    assert len(r4.message.tool_calls) == 2

    r5 = await client.complete(
        ModelRequest(system_prompt="sys", messages=(UserMessage(content="hi"),), tools=tools)
    )
    assert r5.stop_reason == "end_turn"
    assert r5.message.text == "All tests pass now."
    assert r5.message.tool_calls == ()

    # When tools=() (baseline arm), JSON content must NOT be parsed as a tool call
    idx = 0
    r_no_tools = await client.complete(
        ModelRequest(system_prompt="sys", messages=(UserMessage(content="hi"),), tools=())
    )
    assert r_no_tools.stop_reason == "end_turn"
    assert r_no_tools.message.tool_calls == ()


async def test_fallback_tool_calls_parses_unclosed_fence_with_prose() -> None:
    content = (
        "Let's fix this with the `edit_file` tool.\n\n"
        "```\n"
        '{"name": "edit_file", "arguments": {"path": "cart.py", '
        '"old_str": "return round(subtotal - discount_percent, 2)", '
        '"new_str": "return round(subtotal * (1.0 - discount_percent / 100.0), 2)"}}'
    )

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"finish_reason": "stop", "message": {"role": "assistant", "content": content}}
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )

    client = OpenAICompatibleModelClient(
        base_url="http://localhost:11434/v1",
        model="qwen2.5-coder:7b",
        transport=httpx.MockTransport(handler),
    )
    edit_spec = ToolSpec(
        name="edit_file",
        description="Edit file",
        input_schema=EditFileRequest.model_json_schema(),
    )
    resp = await client.complete(
        ModelRequest(
            system_prompt="sys",
            messages=(UserMessage(content="fix"),),
            tools=(edit_spec,),
        )
    )
    assert resp.stop_reason == "tool_use"
    assert len(resp.message.tool_calls) == 1
    assert resp.message.tool_calls[0].tool_name == "edit_file"
    assert isinstance(resp.message.tool_calls[0].arguments, EditFileRequest)
    assert resp.message.tool_calls[0].arguments.path == "cart.py"
