import shutil
from pathlib import Path

import httpx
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
