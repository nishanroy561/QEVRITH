from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TextIO, cast

import httpx

from src.adapters import (
    ConsoleTraceSink,
    FakeModelClient,
    LocalWorkspace,
    ModelClient,
    OpenAICompatibleModelClient,
    PytestRunner,
)
from src.core import run_agent
from src.evals import append_experiment_log, format_experiment_row, run_eval_suite
from src.evals.runner import _scripted_tier0_factory  # pyright: ignore[reportPrivateUsage]
from src.schemas import (
    AppSettings,
    AssistantMessage,
    ConversationMessage,
    EditFileRequest,
    EvalTask,
    ListFilesRequest,
    ModelHardwareMetadata,
    ModelResponse,
    ReadFileRequest,
    RunConfig,
    RunTestsRequest,
    TaskPrompt,
    TokenUsage,
    ToolCall,
)


def _list_ollama_models(base_url: str, timeout_seconds: float = 1.0) -> list[str] | None:
    try:
        resp = httpx.get(f"{base_url.rstrip('/')}/models", timeout=timeout_seconds)
    except httpx.HTTPError:
        return None
    if resp.status_code != 200:
        return None
    try:
        raw_obj = cast(object, resp.json())
    except ValueError:
        return []
    if not isinstance(raw_obj, dict):
        return []
    payload = cast(dict[str, object], raw_obj)
    data = payload.get("data")
    if not isinstance(data, list):
        return []
    names: list[str] = []
    for item in cast(list[object], data):
        if isinstance(item, dict):
            item_dict = cast(dict[str, object], item)
            model_id = item_dict.get("id")
            if isinstance(model_id, str) and model_id:
                names.append(model_id)
    return sorted(set(names))


def _pick_default_model(configured_model: str, installed: list[str] | None) -> str:
    if not installed or configured_model in installed:
        return configured_model
    for candidate in installed:
        if "coder" in candidate.lower():
            return candidate
    return installed[0]


def _scripted_mock_client() -> ModelClient:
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


QEVRITH_BANNER = (
    " ██████╗ ███████╗██╗   ██╗██████╗ ██╗████████╗██╗  ██╗\n"
    "██╔═══██╗██╔════╝██║   ██║██╔══██╗██║╚══██╔══╝██║  ██║\n"
    "██║   ██║█████╗  ██║   ██║██████╔╝██║   ██║   ███████║\n"
    "██║▄▄ ██║██╔══╝  ╚██╗ ██╔╝██╔══██╗██║   ██║   ██╔══██║\n"
    "╚██████╔╝███████╗ ╚████╔╝ ██║  ██║██║   ██║   ██║  ██║\n"
    " ╚══▀▀═╝ ╚══════╝  ╚═══╝  ╚═╝  ╚═╝╚═╝   ╚═╝   ╚═╝  ╚═╝\n"
    "\n"
    "Bounded 4-Tool Python Coding Agent"
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qevrith",
        description=QEVRITH_BANNER,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    chat_p = sub.add_parser("chat", help="Start the interactive QEVRITH coding-agent REPL.")
    chat_p.add_argument("--workspace", type=Path, default=Path("."))
    chat_p.add_argument("--max-turns", type=int, default=8)
    chat_p.add_argument("--seed", type=int, default=42)
    chat_p.add_argument("--mode", choices=("auto", "live", "mock"), default="auto")
    chat_p.add_argument("--model", default=None)
    chat_p.add_argument("--base-url", default=None)

    run_p = sub.add_parser("run", help="Run the 4-tool coding agent on a workspace.")
    run_p.add_argument("--workspace", type=Path, required=True)
    run_p.add_argument("--task-id", default="cli-task")
    run_p.add_argument("--instruction", required=True)
    run_p.add_argument("--max-turns", type=int, default=8)
    run_p.add_argument("--seed", type=int, default=42)
    run_p.add_argument("--mode", choices=("dry-run", "live"), default="live")
    run_p.add_argument("--model", default=None)
    run_p.add_argument("--base-url", default=None)

    eval_p = sub.add_parser("eval", help="Run the Tier-0 evaluation suite.")
    eval_p.add_argument("--fixtures-dir", type=Path, default=Path("data/eval_fixtures"))
    eval_p.add_argument("--seed", type=int, default=42)
    eval_p.add_argument("--mode", choices=("dry-run", "scripted", "live"), default="dry-run")
    eval_p.add_argument("--model", default=None)
    eval_p.add_argument("--base-url", default=None)
    eval_p.add_argument("--out", type=Path, default=None)
    eval_p.add_argument("--log-wiki", action="store_true")
    eval_p.add_argument("--exp-id", default="EXP-CLI")
    eval_p.add_argument("--hypothesis", default="CLI evaluation run")
    return parser


def run_repl(
    *,
    workspace: Path,
    mode: str = "auto",
    model_name: str | None = None,
    base_url: str | None = None,
    max_turns: int = 8,
    seed: int = 42,
    settings: AppSettings | None = None,
    input_fn: Callable[[str], str] = input,
    output_stream: TextIO | None = None,
) -> int:
    """Run the interactive QEVRITH terminal REPL."""
    out = output_stream if output_stream is not None else sys.stdout
    cfg = settings if settings is not None else AppSettings()
    ws_root = workspace.resolve()
    if not ws_root.is_dir():
        print(f"Workspace directory not found: {workspace}", file=sys.stderr)
        return 1

    active_base_url = base_url or cfg.model_base_url
    active_model = model_name or cfg.model_name
    installed_models: list[str] | None = None
    if mode == "mock":
        active_mode = "mock"
    else:
        installed_models = _list_ollama_models(active_base_url)
        if mode == "live" or installed_models is not None:
            active_mode = "live"
            if model_name is None:
                active_model = _pick_default_model(active_model, installed_models)
        else:
            active_mode = "mock"
            print(
                f"[qevrith] Ollama not reachable at {active_base_url}; using mock mode.",
                file=out,
            )

    protect_tests = True
    model_label = active_model if active_mode == "live" else "mock (scripted)"
    print(QEVRITH_BANNER, file=out)
    print("", file=out)
    print(f"  Workspace   {ws_root}", file=out)
    print(f"  Model       {active_mode} · {model_label}", file=out)
    print(f"  Guardrails  tests={'protected' if protect_tests else 'editable'}", file=out)
    print("", file=out)
    print("Commands:", file=out)
    print("  /ws <path>         Switch active workspace directory", file=out)
    print("  /model <name|mock> Switch model (or 'mock' for scripted mode)", file=out)
    print("  /models            List installed local Ollama models", file=out)
    print("  /protect           Toggle tests/ write protection", file=out)
    print("  /clear             Clear conversation history", file=out)
    print("  /help              Show commands", file=out)
    print("  /exit              Exit QEVRITH CLI", file=out)

    history: list[ConversationMessage] = []
    turn_counter = 0
    while True:
        try:
            raw = input_fn("\nqevrith> ")
        except (EOFError, KeyboardInterrupt):
            print("", file=out)
            return 0

        line = raw.strip()
        if not line:
            continue

        if line in {"/exit", "/quit"}:
            return 0
        if line == "/help":
            print(
                "Commands:\n"
                "  /ws <path>         Switch active workspace directory\n"
                "  /model <name|mock> Switch model (or 'mock' for scripted mode)\n"
                "  /models            List installed local Ollama models\n"
                "  /protect           Toggle tests/ write protection\n"
                "  /clear             Clear conversation history\n"
                "  /exit              Exit QEVRITH CLI",
                file=out,
            )
            continue
        if line == "/clear":
            history.clear()
            print("Conversation history cleared.", file=out)
            continue
        if line == "/models":
            found = _list_ollama_models(active_base_url)
            if found is None:
                print(f"Ollama not reachable at {active_base_url}", file=out)
            elif not found:
                print("No local Ollama models installed.", file=out)
            else:
                print("Installed models: " + ", ".join(found), file=out)
            continue
        if line.startswith("/ws "):
            candidate = Path(line[4:].strip()).expanduser().resolve()
            if not candidate.is_dir():
                print(f"Directory not found: {candidate}", file=out)
            else:
                ws_root = candidate
                history.clear()
                print(f"Workspace -> {ws_root}", file=out)
            continue
        if line.startswith("/model "):
            target_model = line[7:].strip()
            if target_model == "mock":
                active_mode = "mock"
                print("Model -> mock (scripted)", file=out)
            elif target_model:
                active_mode = "live"
                active_model = target_model
                print(f"Model -> live ({active_model})", file=out)
            continue
        if line == "/protect":
            protect_tests = not protect_tests
            print(f"Tests protection -> {'protected' if protect_tests else 'editable'}", file=out)
            continue

        turn_counter += 1
        client: ModelClient = (
            OpenAICompatibleModelClient(
                base_url=active_base_url,
                model=active_model,
                api_key=cfg.openai_api_key,
                timeout_seconds=max(cfg.request_timeout_seconds, 180.0),
            )
            if active_mode == "live"
            else _scripted_mock_client()
        )
        outcome = asyncio.run(
            run_agent(
                task=TaskPrompt(task_id=f"repl-{turn_counter}", instruction=line),
                config=RunConfig(
                    workspace_root=ws_root,
                    max_turns=max_turns,
                    protect_tests_dir=protect_tests,
                    seed=seed,
                ),
                model=client,
                workspace=LocalWorkspace(ws_root, protect_tests_dir=protect_tests),
                test_runner=PytestRunner(ws_root, timeout_seconds=cfg.request_timeout_seconds),
                trace_sink=ConsoleTraceSink(stream=out),
                initial_messages=history,
            )
        )
        if outcome.status != "error":
            history = list(outcome.messages)
        if outcome.final_answer:
            print(f"\n{outcome.final_answer}", file=out)
        blocked = (
            outcome.safety.blocked_path_escapes
            + outcome.safety.blocked_disallowed_commands
            + outcome.safety.blocked_test_edits
        )
        print(
            f"[status={outcome.status} turns={outcome.turns_used} "
            f"tokens={outcome.usage.input_tokens + outcome.usage.output_tokens} "
            f"blocked={blocked}]",
            file=out,
        )


def main(argv: Sequence[str] | None = None) -> int:
    raw_args = list(argv) if argv is not None else sys.argv[1:]
    if not raw_args:
        raw_args = ["chat"]
    elif raw_args[0] not in {"run", "eval", "chat", "-h", "--help"}:
        raw_args = ["run", "--workspace", ".", "--instruction", " ".join(raw_args)]

    parser = _build_parser()
    args = parser.parse_args(raw_args)
    settings = AppSettings()

    if args.command == "chat":
        return run_repl(
            workspace=args.workspace,
            mode=args.mode,
            model_name=args.model,
            base_url=args.base_url,
            max_turns=args.max_turns,
            seed=args.seed,
            settings=settings,
        )

    if args.command == "run":
        ws_root: Path = args.workspace.resolve()
        if not ws_root.is_dir():
            print(f"Workspace directory not found: {args.workspace}", file=sys.stderr)
            return 1

        model: ModelClient
        if args.mode == "live":
            live_base_url = args.base_url or settings.model_base_url
            live_model = args.model or _pick_default_model(
                settings.model_name,
                _list_ollama_models(live_base_url),
            )
            model = OpenAICompatibleModelClient(
                base_url=live_base_url,
                model=live_model,
                api_key=settings.openai_api_key,
                timeout_seconds=max(settings.request_timeout_seconds, 180.0),
            )
        else:
            model = FakeModelClient(
                responses=[
                    ModelResponse(
                        message=AssistantMessage(text="Dry-run completed without edits."),
                        stop_reason="end_turn",
                    )
                ]
            )

        outcome = asyncio.run(
            run_agent(
                task=TaskPrompt(task_id=args.task_id, instruction=args.instruction),
                config=RunConfig(
                    workspace_root=ws_root,
                    max_turns=args.max_turns,
                    seed=args.seed,
                ),
                model=model,
                workspace=LocalWorkspace(ws_root, protect_tests_dir=True),
                test_runner=PytestRunner(ws_root, timeout_seconds=settings.request_timeout_seconds),
                trace_sink=ConsoleTraceSink(),
            )
        )
        print(outcome.model_dump_json(indent=2))
        return 0 if outcome.status == "completed" else 1

    factory: Callable[[EvalTask], ModelClient]
    if args.mode == "live":
        model_name = args.model or settings.model_name
        base_url = args.base_url or settings.model_base_url

        def _live_factory(_task: EvalTask) -> ModelClient:
            return OpenAICompatibleModelClient(
                base_url=base_url,
                model=model_name,
                api_key=settings.openai_api_key,
                timeout_seconds=120.0,
            )

        factory = _live_factory
        hw = ModelHardwareMetadata(
            model_id=f"ollama/{model_name}",
            precision="Q4_K_M",
            device="local",
        )
    elif args.mode == "scripted":
        factory = _scripted_tier0_factory
        hw = ModelHardwareMetadata(model_id="fake-scripted-model", precision="N/A", device="local")
    else:

        def _dry_factory(_task: EvalTask) -> ModelClient:
            return FakeModelClient(
                responses=[
                    ModelResponse(
                        message=AssistantMessage(text="Zero-edit dry run."),
                        stop_reason="end_turn",
                    )
                ]
            )

        factory = _dry_factory
        hw = ModelHardwareMetadata(model_id="zero-edit-dry-run", precision="N/A", device="local")

    report = asyncio.run(
        run_eval_suite(
            fixtures_dir=args.fixtures_dir,
            model_factory=factory,
            seed=args.seed,
            model_hardware=hw,
        )
    )
    json_out = report.model_dump_json(indent=2)
    print(json_out)

    if args.out is not None:
        args.out.write_text(json_out + "\n", encoding="utf-8")

    if args.log_wiki:
        row = format_experiment_row(
            report,
            exp_id=args.exp_id,
            hypothesis=args.hypothesis,
            notes="Logged via qevrith eval --log-wiki",
        )
        append_experiment_log(Path("docs/wiki/experiments/log.md"), row, exp_id=args.exp_id)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
