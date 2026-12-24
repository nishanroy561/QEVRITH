import shutil
from pathlib import Path

import httpx
import pytest
from src.adapters import FakeModelClient, ModelClient
from src.api import create_app
from src.schemas import (
    AssistantMessage,
    EditFileRequest,
    ModelResponse,
    RunTestsRequest,
    TokenUsage,
    ToolCall,
)


async def test_health_endpoint() -> None:
    app = create_app()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "version": "0.1.0"}


async def test_runs_endpoint_happy_path_and_validation(tmp_path: Path) -> None:
    repo = tmp_path / "cart_repo"
    shutil.copytree(
        Path("data/eval_fixtures/01_cart_discount"),
        repo,
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
    )

    def scripted_factory() -> ModelClient:
        return FakeModelClient(
            responses=[
                ModelResponse(
                    message=AssistantMessage(
                        tool_calls=(
                            ToolCall(
                                call_id="c1",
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
                    usage=TokenUsage(input_tokens=30, output_tokens=15),
                ),
                ModelResponse(
                    message=AssistantMessage(
                        tool_calls=(
                            ToolCall(
                                call_id="c2",
                                tool_name="run_tests",
                                arguments=RunTestsRequest(),
                            ),
                        )
                    ),
                    stop_reason="tool_use",
                    usage=TokenUsage(input_tokens=20, output_tokens=10),
                ),
                ModelResponse(
                    message=AssistantMessage(text="Fixed cart.py and tests pass."),
                    stop_reason="end_turn",
                    usage=TokenUsage(input_tokens=15, output_tokens=8),
                ),
            ]
        )

    app = create_app(allowed_workspace_root=tmp_path, model_factory=scripted_factory)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        ok_resp = await client.post(
            "/runs",
            json={
                "task_id": "cart-api",
                "instruction": "Fix discount bug in cart.py",
                "workspace_root": str(repo),
            },
        )
        assert ok_resp.status_code == 200
        data = ok_resp.json()
        assert data["outcome"]["status"] == "completed"
        assert data["outcome"]["turns_used"] == 3

        extra_resp = await client.post(
            "/runs",
            json={
                "task_id": "cart-api",
                "instruction": "Fix bug",
                "workspace_root": str(repo),
                "unexpected_key": 1,
            },
        )
        assert extra_resp.status_code == 422

        escape_resp = await client.post(
            "/runs",
            json={
                "task_id": "cart-api",
                "instruction": "Fix bug",
                "workspace_root": "/etc",
            },
        )
        assert escape_resp.status_code == 400

        missing_resp = await client.post(
            "/runs",
            json={
                "task_id": "cart-api",
                "instruction": "Fix bug",
                "workspace_root": str(tmp_path / "does_not_exist"),
            },
        )
        assert missing_resp.status_code == 400


def test_cli_run_and_eval(tmp_path: Path) -> None:
    from src.api.cli import main as cli_main

    repo = tmp_path / "cart_cli"
    shutil.copytree(
        Path("data/eval_fixtures/01_cart_discount"),
        repo,
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
    )

    rc_run = cli_main(
        [
            "run",
            "--workspace",
            str(repo),
            "--task-id",
            "01_cart_discount",
            "--instruction",
            "Fix cart discount",
            "--mode",
            "dry-run",
        ]
    )
    assert rc_run == 0

    out_report = tmp_path / "report.json"
    rc_eval = cli_main(
        [
            "eval",
            "--fixtures-dir",
            "data/eval_fixtures",
            "--mode",
            "dry-run",
            "--out",
            str(out_report),
        ]
    )
    assert rc_eval == 0
    assert out_report.is_file()


async def test_demo_script_runs_deterministically() -> None:
    from scripts.demo import run_demo

    outcome, initial_passed, final_passed = await run_demo(live=False, seed=42)
    assert initial_passed is False
    assert final_passed is True
    assert outcome.status == "completed"
    assert outcome.turns_used == 5


async def test_demo_auto_falls_back_to_mock_when_ollama_unreachable() -> None:
    from scripts.demo import run_demo

    outcome, initial_passed, final_passed = await run_demo(
        provider="auto",
        base_url="http://127.0.0.1:1/v1",
        seed=42,
    )
    assert initial_passed is False
    assert final_passed is True
    assert outcome.status == "completed"
    assert outcome.turns_used == 5


def test_docker_packaging_files_valid() -> None:
    pyproject_text = Path("pyproject.toml").read_text(encoding="utf-8")
    dockerfile_text = Path("Dockerfile").read_text(encoding="utf-8")
    dockerignore_text = Path(".dockerignore").read_text(encoding="utf-8")
    compose_text = Path("docker-compose.yml").read_text(encoding="utf-8")

    deps_section = pyproject_text.split("[dependency-groups]", 1)[0]
    assert '"pytest>=8.3"' in deps_section
    assert "USER appuser" in dockerfile_text
    assert "HEALTHCHECK" in dockerfile_text
    assert ".venv/" in dockerignore_text
    assert "api:" in compose_text
    assert "demo:" in compose_text
    assert "ollama:" in compose_text


def test_cli_interactive_repl_slash_commands_and_prompt(tmp_path: Path) -> None:
    from io import StringIO

    from src.api.cli import run_repl

    assert not Path("src/api/static").exists()
    assert not Path("src/api/dashboard.py").exists()

    repo = tmp_path / "cart_repl"
    shutil.copytree(
        Path("data/eval_fixtures/01_cart_discount"),
        repo,
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
    )

    inputs = iter(
        [
            "/help",
            "/model mock",
            "Fix the percentage discount bug in cart.py",
            "/exit",
        ]
    )
    buf = StringIO()
    rc = run_repl(
        workspace=repo,
        mode="mock",
        input_fn=lambda _prompt: next(inputs),
        output_stream=buf,
    )
    out = buf.getvalue()
    assert rc == 0
    assert "Commands:" in out
    assert "Model -> mock" in out
    assert "status=completed" in out


def test_apply_exact_edit_allows_empty_existing_file_only() -> None:
    from src.core.guardrails import apply_exact_edit
    from src.schemas import ToolExecutionError

    content, created, replacements = apply_exact_edit(
        "",
        path="index.html",
        old_str="",
        new_str="<h1>Sun & Moon</h1>",
    )
    assert content == "<h1>Sun & Moon</h1>"
    assert created is False
    assert replacements == 1

    with pytest.raises(ToolExecutionError) as exc_info:
        apply_exact_edit("x = 1", path="a.py", old_str="", new_str="x = 2")
    assert exc_info.value.error_code == "ambiguous_match"


def test_cli_repl_auto_selects_installed_ollama_model(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from io import StringIO

    from src.api import cli as cli_mod

    def _fake_models(_url: str) -> list[str]:
        return ["llama3.2:3b", "qwen2.5-coder:7b"]

    monkeypatch.setattr(cli_mod, "_list_ollama_models", _fake_models)
    buf = StringIO()
    inputs = iter(["/models", "/exit"])
    rc = cli_mod.run_repl(
        workspace=tmp_path,
        mode="auto",
        input_fn=lambda _p: next(inputs),
        output_stream=buf,
    )
    out = buf.getvalue()
    assert rc == 0
    assert "live · qwen2.5-coder:7b" in out
    assert "Installed models: llama3.2:3b, qwen2.5-coder:7b" in out


def test_cli_trace_formats_compact_edit_summary(tmp_path: Path) -> None:
    from io import StringIO

    from src.api.cli import run_repl

    repo = tmp_path / "cart_trace"
    shutil.copytree(
        Path("data/eval_fixtures/01_cart_discount"),
        repo,
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
    )
    inputs = iter(["Fix cart.py", "/exit"])
    buf = StringIO()
    rc = run_repl(
        workspace=repo,
        mode="mock",
        input_fn=lambda _p: next(inputs),
        output_stream=buf,
    )
    out = buf.getvalue()
    assert rc == 0
    assert "tool_call (edit_file): cart.py (-1 / +1 lines)" in out
    assert '"new_str"' not in out


async def test_run_agent_preserves_initial_messages_across_turns(tmp_path: Path) -> None:
    from src.adapters import InMemoryWorkspace, MemoryTraceSink
    from src.adapters.fakes import FakeTestRunner
    from src.core import run_agent
    from src.schemas import ModelRequest, RunConfig, TaskPrompt, UserMessage

    seen_requests: list[ModelRequest] = []

    class _CaptureModel:
        async def complete(self, request: ModelRequest) -> ModelResponse:
            seen_requests.append(request)
            return ModelResponse(
                message=AssistantMessage(text=f"Reply {len(seen_requests)}"),
                stop_reason="end_turn",
            )

    ws = InMemoryWorkspace({"index.html": "<h1>Hi</h1>"})
    runner = FakeTestRunner(results=[])
    cfg = RunConfig(workspace_root=tmp_path)

    out1 = await run_agent(
        task=TaskPrompt(task_id="t1", instruction="Make sun and moon"),
        config=cfg,
        model=_CaptureModel(),
        workspace=ws,
        test_runner=runner,
        trace_sink=MemoryTraceSink(),
    )
    await run_agent(
        task=TaskPrompt(task_id="t2", instruction="fix the orbits"),
        config=cfg,
        model=_CaptureModel(),
        workspace=ws,
        test_runner=runner,
        trace_sink=MemoryTraceSink(),
        initial_messages=out1.messages,
    )

    assert len(seen_requests) == 2
    second_msgs = seen_requests[1].messages
    assert len(second_msgs) == 3
    assert isinstance(second_msgs[0], UserMessage)
    assert second_msgs[0].content == "Make sun and moon"
    assert isinstance(second_msgs[2], UserMessage)
    assert second_msgs[2].content == "fix the orbits"
