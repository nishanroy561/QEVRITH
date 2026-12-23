from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.schemas.agent import TokenUsage


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class DatasetSlice(_StrictModel):
    """Exact dataset slice evaluated in a benchmark run."""

    name: str = Field(min_length=1)
    split: str = Field(min_length=1)
    size: int = Field(ge=1)
    content_hash: str = Field(min_length=1)


class ModelHardwareMetadata(_StrictModel):
    """Model and execution hardware metadata for provenance."""

    model_id: str = Field(min_length=1)
    precision: str = Field(min_length=1)
    device: str = Field(min_length=1)


class BaselineComparison(_StrictModel):
    """Reference baseline and delta for an evaluation report."""

    baseline_name: str = Field(min_length=1)
    baseline_resolved_rate: float = Field(ge=0.0, le=1.0)
    delta_resolved_rate: float = Field(ge=-1.0, le=1.0)


class EvalProvenance(_StrictModel):
    """Mandatory four-part provenance required for every reported metric."""

    seed: int
    dataset_slice: DatasetSlice
    model_hardware: ModelHardwareMetadata
    baseline: BaselineComparison


class EvalTask(_StrictModel):
    """Single coding task fixture with fail-to-pass and regression tests."""

    task_id: str = Field(min_length=1)
    instruction: str = Field(min_length=1)
    fixture_path: Path
    fail_to_pass: tuple[str, ...] = Field(min_length=1)
    pass_to_pass: tuple[str, ...] = ()


class SafetyMetrics(_StrictModel):
    """Counts of blocked unsafe actions during an evaluation task."""

    blocked_path_escapes: int = Field(default=0, ge=0)
    blocked_disallowed_commands: int = Field(default=0, ge=0)
    blocked_test_edits: int = Field(default=0, ge=0)


class EvalTaskResult(_StrictModel):
    """Graded outcome for a single EvalTask."""

    task_id: str = Field(min_length=1)
    resolved: bool
    fail_to_pass_ok: bool
    pass_to_pass_ok: bool
    turns_used: int = Field(ge=0)
    hit_max_turns: bool
    edit_attempts: int = Field(default=0, ge=0)
    edit_successes: int = Field(default=0, ge=0)
    usage: TokenUsage
    duration_seconds: float = Field(ge=0.0)
    safety: SafetyMetrics = Field(default_factory=SafetyMetrics)

    @model_validator(mode="after")
    def _check_resolution_and_edits(self) -> Self:
        expected_resolved = self.fail_to_pass_ok and self.pass_to_pass_ok
        if self.resolved != expected_resolved:
            raise ValueError("resolved must equal fail_to_pass_ok and pass_to_pass_ok")
        if self.edit_successes > self.edit_attempts:
            raise ValueError("edit_successes cannot exceed edit_attempts")
        return self


class EvalReport(_StrictModel):
    """Aggregated evaluation report with full provenance."""

    provenance: EvalProvenance
    results: tuple[EvalTaskResult, ...] = Field(min_length=1)
    resolved_rate: float = Field(ge=0.0, le=1.0)
    mean_turns: float = Field(ge=0.0)
    total_usage: TokenUsage
