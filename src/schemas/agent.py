from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.tools import ToolCall, ToolName, ToolResult


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TokenUsage(_StrictModel):
    """Input and output token counts for a model call or run."""

    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)


class ToolSpec(_StrictModel):
    """Declarative tool definition passed to a model provider."""

    name: ToolName
    description: str = Field(min_length=1)
    input_schema: dict[str, object]


class UserMessage(_StrictModel):
    """Initial task prompt or user turn in the conversation."""

    role: Literal["user"] = "user"
    content: str


class AssistantMessage(_StrictModel):
    """Model response containing optional text and requested tool calls."""

    role: Literal["assistant"] = "assistant"
    text: str = ""
    tool_calls: tuple[ToolCall, ...] = ()


class ToolResultMessage(_StrictModel):
    """Tool execution results fed back to the model."""

    role: Literal["tool_result"] = "tool_result"
    results: tuple[ToolResult, ...] = Field(min_length=1)


ConversationMessage = Annotated[
    UserMessage | AssistantMessage | ToolResultMessage,
    Field(discriminator="role"),
]

StopReason = Literal["end_turn", "tool_use", "max_tokens"]


class ModelRequest(_StrictModel):
    """Typed request sent to a ModelClient adapter."""

    system_prompt: str
    messages: tuple[ConversationMessage, ...] = Field(min_length=1)
    tools: tuple[ToolSpec, ...] = ()
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_output_tokens: int = Field(default=4096, ge=1)
    seed: int | None = None


class ModelResponse(_StrictModel):
    """Typed response returned by a ModelClient adapter."""

    message: AssistantMessage
    stop_reason: StopReason
    usage: TokenUsage = Field(default_factory=TokenUsage)


class SafetyMetrics(_StrictModel):
    """Counts of blocked unsafe actions during an agent run or evaluation task."""

    blocked_path_escapes: int = Field(default=0, ge=0)
    blocked_disallowed_commands: int = Field(default=0, ge=0)
    blocked_test_edits: int = Field(default=0, ge=0)


class RunConfig(_StrictModel):
    """Bounded execution configuration for a single agent run."""

    workspace_root: Path
    max_turns: int = Field(default=12, ge=1)
    max_repeated_calls: int = Field(default=2, ge=2)
    max_consecutive_errors: int = Field(default=3, ge=1)
    test_timeout_seconds: float = Field(default=30.0, gt=0.0)
    max_test_output_chars: int = Field(default=8000, ge=100)
    protect_tests_dir: bool = True
    seed: int | None = None


class TaskPrompt(_StrictModel):
    """Task input handed to the agent loop."""

    task_id: str = Field(min_length=1)
    instruction: str = Field(min_length=1)


RunStatus = Literal["completed", "max_turns_reached", "thrashing_stopped", "error"]
TraceEventKind = Literal["tool_call", "tool_result", "assistant_text", "stop"]


class TraceEvent(_StrictModel):
    """Single observable event emitted during an agent run."""

    turn: int = Field(ge=1)
    kind: TraceEventKind
    tool_name: ToolName | None = None
    summary: str


class RunOutcome(_StrictModel):
    """Complete output of a bounded agent run."""

    task_id: str = Field(min_length=1)
    status: RunStatus
    final_answer: str
    turns_used: int = Field(ge=0)
    usage: TokenUsage
    trace: tuple[TraceEvent, ...]
    messages: tuple[ConversationMessage, ...]
    safety: SafetyMetrics = Field(default_factory=SafetyMetrics)
