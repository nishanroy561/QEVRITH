from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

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
    EvalTask,
    ModelHardwareMetadata,
    ModelResponse,
    RunConfig,
    TaskPrompt,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="qevrith", description="QEVRITH coding agent CLI.")
    sub = parser.add_subparsers(dest="command", required=True)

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


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    settings = AppSettings()

    if args.command == "run":
        ws_root: Path = args.workspace.resolve()
        if not ws_root.is_dir():
            print(f"Workspace directory not found: {args.workspace}", file=sys.stderr)
            return 1

        model: ModelClient
        if args.mode == "live":
            model = OpenAICompatibleModelClient(
                base_url=args.base_url or settings.model_base_url,
                model=args.model or settings.model_name,
                api_key=settings.openai_api_key,
                timeout_seconds=settings.request_timeout_seconds,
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
