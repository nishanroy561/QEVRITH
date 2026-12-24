from collections.abc import Callable
from io import StringIO
from pathlib import Path

from fastapi import FastAPI, HTTPException

from src.adapters import (
    ConsoleTraceSink,
    LocalWorkspace,
    ModelClient,
    OpenAICompatibleModelClient,
    PytestRunner,
)
from src.core import run_agent
from src.schemas import (
    AppSettings,
    HealthResponse,
    RunConfig,
    RunRequest,
    RunResponse,
    TaskPrompt,
)


def create_app(
    *,
    settings: AppSettings | None = None,
    allowed_workspace_root: Path | None = None,
    model_factory: Callable[[], ModelClient] | None = None,
) -> FastAPI:
    """Create the FastAPI application exposing /health and /runs."""
    runtime_settings = settings if settings is not None else AppSettings()
    allowed_root = (
        allowed_workspace_root.resolve()
        if allowed_workspace_root is not None
        else Path.cwd().resolve()
    )

    def _default_model_factory() -> ModelClient:
        return OpenAICompatibleModelClient(
            base_url=runtime_settings.model_base_url,
            model=runtime_settings.model_name,
            api_key=runtime_settings.openai_api_key,
            timeout_seconds=runtime_settings.request_timeout_seconds,
        )

    resolve_model = model_factory if model_factory is not None else _default_model_factory

    application = FastAPI(title="QEVRITH Coding Agent API", version="0.1.0")

    @application.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse()

    @application.post("/runs", response_model=RunResponse)
    async def create_run(request: RunRequest) -> RunResponse:
        resolved_ws = request.workspace_root.resolve()
        if not resolved_ws.is_relative_to(allowed_root):
            raise HTTPException(
                status_code=400,
                detail=f"workspace_root must be inside {allowed_root}",
            )
        if not resolved_ws.is_dir():
            raise HTTPException(
                status_code=400,
                detail=f"workspace_root does not exist: {request.workspace_root}",
            )

        workspace = LocalWorkspace(resolved_ws, protect_tests_dir=request.protect_tests_dir)
        runner = PytestRunner(resolved_ws, timeout_seconds=runtime_settings.request_timeout_seconds)
        sink = ConsoleTraceSink(stream=StringIO())

        outcome = await run_agent(
            task=TaskPrompt(task_id=request.task_id, instruction=request.instruction),
            config=RunConfig(
                workspace_root=resolved_ws,
                max_turns=request.max_turns,
                protect_tests_dir=request.protect_tests_dir,
                seed=request.seed,
            ),
            model=resolve_model(),
            workspace=workspace,
            test_runner=runner,
            trace_sink=sink,
        )
        return RunResponse(outcome=outcome)

    return application


app = create_app()
