from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.agent import RunOutcome


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class HealthResponse(_StrictModel):
    """Health check response returned by GET /health."""

    status: Literal["ok"] = "ok"
    version: str = "0.1.0"


class RunRequest(_StrictModel):
    """Validated request payload for POST /runs."""

    task_id: str = Field(min_length=1)
    instruction: str = Field(min_length=1)
    workspace_root: Path
    max_turns: int = Field(default=8, ge=1, le=50)
    seed: int | None = 42
    protect_tests_dir: bool = True


class RunResponse(_StrictModel):
    """Validated response payload for POST /runs."""

    outcome: RunOutcome
