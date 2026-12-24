from __future__ import annotations

import argparse
import asyncio
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Literal

import httpx

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from src.adapters import (  # noqa: E402
    ConsoleTraceSink,
    FakeModelClient,
    LocalWorkspace,
    ModelClient,
    OpenAICompatibleModelClient,
    PytestRunner,
)
from src.core import run_agent  # noqa: E402
from src.schemas import (  # noqa: E402
    AssistantMessage,
    EditFileRequest,
    ListFilesRequest,
    ModelResponse,
    ReadFileRequest,
    RunConfig,
    RunOutcome,
    RunTestsRequest,
    TaskPrompt,
    TokenUsage,
    ToolCall,
)

DemoProvider = Literal["auto", "mock", "ollama"]


def _scripted_demo_model() -> ModelClient:
    return FakeModelClient(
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


def _ollama_available(base_url: str, timeout_seconds: float = 1.5) -> bool:
    try:
        resp = httpx.get(f"{base_url.rstrip('/')}/models", timeout=timeout_seconds)
    except httpx.HTTPError:
        return False
    return resp.status_code == 200


async def run_demo(
    *,
    live: bool = False,
    provider: DemoProvider | None = None,
    model_name: str = "qwen2.5-coder:7b",
    base_url: str = "http://localhost:11434/v1",
    seed: int = 42,
) -> tuple[RunOutcome, bool, bool]:
    """Run the deterministic shopping-cart bug-fix demo in a TemporaryDirectory."""
    effective_provider: DemoProvider
    if live or provider == "ollama":
        effective_provider = "ollama"
    elif provider == "auto":
        if _ollama_available(base_url):
            effective_provider = "ollama"
        else:
            print(
                f"Ollama not reachable at {base_url}; "
                f"falling back to deterministic mock provider (seed={seed})."
            )
            effective_provider = "mock"
    else:
        effective_provider = "mock"

    fixture_dir = Path("data/eval_fixtures/01_cart_discount")
    with tempfile.TemporaryDirectory(prefix="qevrith_demo_") as tmp:
        repo_dir = Path(tmp) / "shopping_cart"
        shutil.copytree(
            fixture_dir,
            repo_dir,
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
        )

        workspace = LocalWorkspace(repo_dir, protect_tests_dir=True)
        runner = PytestRunner(repo_dir, timeout_seconds=15.0)
        sink = ConsoleTraceSink()

        initial_passed = runner.run_tests(RunTestsRequest()).passed
        model: ModelClient = (
            OpenAICompatibleModelClient(base_url=base_url, model=model_name, timeout_seconds=120.0)
            if effective_provider == "ollama"
            else _scripted_demo_model()
        )

        outcome = await run_agent(
            task=TaskPrompt(
                task_id="demo-cart-discount",
                instruction=(
                    "Fix the percentage discount bug in cart.py so all tests in "
                    "tests/test_cart.py pass."
                ),
            ),
            config=RunConfig(workspace_root=repo_dir, max_turns=8, seed=seed),
            model=model,
            workspace=workspace,
            test_runner=runner,
            trace_sink=sink,
        )
        final_passed = runner.run_tests(RunTestsRequest()).passed
        return outcome, initial_passed, final_passed


def main() -> None:
    default_base_url = os.environ.get("MODEL_BASE_URL", "http://localhost:11434/v1")
    default_model = os.environ.get("MODEL_NAME", "qwen2.5-coder:7b")

    parser = argparse.ArgumentParser(description="Run deterministic QEVRITH shopping-cart demo.")
    parser.add_argument(
        "--provider",
        choices=("auto", "mock", "ollama"),
        default="auto",
        help="Model provider: auto (Ollama if reachable, else mock), mock, or ollama.",
    )
    parser.add_argument("--live", action="store_true", help="Alias for --provider ollama.")
    parser.add_argument("--model", default=default_model)
    parser.add_argument("--base-url", default=default_base_url)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    outcome, initial_passed, final_passed = asyncio.run(
        run_demo(
            live=args.live,
            provider=args.provider,
            model_name=args.model,
            base_url=args.base_url,
            seed=args.seed,
        )
    )
    print(
        f"\nDemo result: status={outcome.status}, turns={outcome.turns_used}, "
        f"initial_passed={initial_passed}, final_passed={final_passed}"
    )


if __name__ == "__main__":
    main()
