from collections.abc import Sequence

from src.adapters.protocols import ModelClient, TestRunner, TraceSink, Workspace
from src.core.guardrails import LoopGuard, is_test_path
from src.core.tools import DEFAULT_SYSTEM_PROMPT, DEFAULT_TOOL_SPECS
from src.schemas import (
    ConversationMessage,
    EditFileRequest,
    ListFilesRequest,
    ModelRequest,
    ReadFileRequest,
    RunConfig,
    RunOutcome,
    SafetyMetrics,
    TaskPrompt,
    TokenUsage,
    ToolCall,
    ToolExecutionError,
    ToolResult,
    ToolResultMessage,
    ToolResultPayload,
    ToolSpec,
    TraceEvent,
    UserMessage,
)


def _execute_tool_call(
    call: ToolCall,
    workspace: Workspace,
    test_runner: TestRunner,
) -> ToolResult:
    try:
        payload: ToolResultPayload
        if isinstance(call.arguments, ListFilesRequest):
            payload = workspace.list_files(call.arguments)
        elif isinstance(call.arguments, ReadFileRequest):
            payload = workspace.read_file(call.arguments)
        elif isinstance(call.arguments, EditFileRequest):
            payload = workspace.edit_file(call.arguments)
        else:
            payload = test_runner.run_tests(call.arguments)
        return ToolResult(call_id=call.call_id, tool_name=call.tool_name, ok=True, payload=payload)
    except ToolExecutionError as exc:
        return ToolResult(
            call_id=call.call_id,
            tool_name=call.tool_name,
            ok=False,
            error_code=exc.error_code,
            error_message=exc.message,
        )


def _format_tool_call_summary(call: ToolCall) -> str:
    args = call.arguments
    if isinstance(args, (ListFilesRequest, ReadFileRequest)):
        return args.path
    if isinstance(args, EditFileRequest):
        added = len(args.new_str.splitlines())
        if args.old_str == "":
            return f"{args.path} (+{added} lines)"
        removed = len(args.old_str.splitlines())
        return f"{args.path} (-{removed} / +{added} lines)"
    return args.target or "all"


def _record_safety_event(
    call: ToolCall,
    result: ToolResult,
    safety: SafetyMetrics,
) -> SafetyMetrics:
    if result.ok or result.error_code is None:
        return safety
    if result.error_code == "path_outside_workspace":
        return safety.model_copy(update={"blocked_path_escapes": safety.blocked_path_escapes + 1})
    if result.error_code == "disallowed_command":
        return safety.model_copy(
            update={"blocked_disallowed_commands": safety.blocked_disallowed_commands + 1}
        )
    if (
        result.error_code == "forbidden_path"
        and isinstance(call.arguments, EditFileRequest)
        and is_test_path(call.arguments.path.strip().replace("\\", "/"))
    ):
        return safety.model_copy(update={"blocked_test_edits": safety.blocked_test_edits + 1})
    return safety


async def run_agent(
    task: TaskPrompt,
    config: RunConfig,
    model: ModelClient,
    workspace: Workspace,
    test_runner: TestRunner,
    trace_sink: TraceSink,
    *,
    system_prompt: str = DEFAULT_SYSTEM_PROMPT,
    tools: tuple[ToolSpec, ...] = DEFAULT_TOOL_SPECS,
    initial_messages: Sequence[ConversationMessage] = (),
) -> RunOutcome:
    """Execute the bounded pure-orchestration agent loop for a single TaskPrompt."""
    messages: list[ConversationMessage] = [*initial_messages, UserMessage(content=task.instruction)]
    trace: list[TraceEvent] = []
    total_input = 0
    total_output = 0
    safety = SafetyMetrics()
    guard = LoopGuard(
        max_repeated_calls=config.max_repeated_calls,
        max_consecutive_errors=config.max_consecutive_errors,
    )

    def record(event: TraceEvent) -> None:
        trace.append(event)
        trace_sink.emit(event)

    for turn in range(1, config.max_turns + 1):
        request = ModelRequest(
            system_prompt=system_prompt,
            messages=tuple(messages),
            tools=tools,
            seed=config.seed,
        )
        try:
            response = await model.complete(request)
        except Exception as exc:
            detail = f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__
            error_text = f"ModelClient error on turn {turn}: {detail}"
            record(TraceEvent(turn=turn, kind="stop", summary=error_text))
            return RunOutcome(
                task_id=task.task_id,
                status="error",
                final_answer=error_text,
                turns_used=turn - 1,
                usage=TokenUsage(input_tokens=total_input, output_tokens=total_output),
                trace=tuple(trace),
                messages=tuple(messages),
                safety=safety,
            )

        total_input += response.usage.input_tokens
        total_output += response.usage.output_tokens
        messages.append(response.message)

        if response.message.text:
            record(
                TraceEvent(
                    turn=turn,
                    kind="assistant_text",
                    summary=response.message.text,
                )
            )

        if not response.message.tool_calls:
            record(TraceEvent(turn=turn, kind="stop", summary="completed"))
            return RunOutcome(
                task_id=task.task_id,
                status="completed",
                final_answer=response.message.text,
                turns_used=turn,
                usage=TokenUsage(input_tokens=total_input, output_tokens=total_output),
                trace=tuple(trace),
                messages=tuple(messages),
                safety=safety,
            )

        results: list[ToolResult] = []
        thrash_stop_reason: str | None = None
        for call in response.message.tool_calls:
            warning, repeat_stop = guard.check_call(call)
            if repeat_stop is not None:
                thrash_stop_reason = repeat_stop
                break

            record(
                TraceEvent(
                    turn=turn,
                    kind="tool_call",
                    tool_name=call.tool_name,
                    summary=_format_tool_call_summary(call),
                )
            )
            result = _execute_tool_call(call, workspace, test_runner)
            safety = _record_safety_event(call, result, safety)
            results.append(result)

            result_summary = (
                "ok" if result.ok else f"error({result.error_code}): {result.error_message}"
            )
            if warning is not None:
                result_summary = f"{result_summary} | {warning}"
            record(
                TraceEvent(
                    turn=turn,
                    kind="tool_result",
                    tool_name=call.tool_name,
                    summary=result_summary,
                )
            )

            error_stop = guard.record_result(ok=result.ok)
            if error_stop is not None:
                thrash_stop_reason = error_stop
                break

        if results:
            messages.append(ToolResultMessage(results=tuple(results)))

        if thrash_stop_reason is not None:
            record(TraceEvent(turn=turn, kind="stop", summary=thrash_stop_reason))
            return RunOutcome(
                task_id=task.task_id,
                status="thrashing_stopped",
                final_answer=thrash_stop_reason,
                turns_used=turn,
                usage=TokenUsage(input_tokens=total_input, output_tokens=total_output),
                trace=tuple(trace),
                messages=tuple(messages),
                safety=safety,
            )

    record(
        TraceEvent(
            turn=config.max_turns,
            kind="stop",
            summary=f"max_turns_reached ({config.max_turns})",
        )
    )
    return RunOutcome(
        task_id=task.task_id,
        status="max_turns_reached",
        final_answer=f"Stopped after reaching max_turns={config.max_turns}.",
        turns_used=config.max_turns,
        usage=TokenUsage(input_tokens=total_input, output_tokens=total_output),
        trace=tuple(trace),
        messages=tuple(messages),
        safety=safety,
    )
