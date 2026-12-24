from src.adapters import ModelClient, TestRunner, TraceSink, Workspace
from src.core.tools import DEFAULT_SYSTEM_PROMPT, DEFAULT_TOOL_SPECS
from src.schemas import (
    ConversationMessage,
    EditFileRequest,
    ListFilesRequest,
    ModelRequest,
    ReadFileRequest,
    RunConfig,
    RunOutcome,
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
) -> RunOutcome:
    """Execute the bounded pure-orchestration agent loop for a single TaskPrompt."""
    messages: list[ConversationMessage] = [UserMessage(content=task.instruction)]
    trace: list[TraceEvent] = []
    total_input = 0
    total_output = 0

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
            error_text = f"ModelClient error on turn {turn}: {exc}"
            record(TraceEvent(turn=turn, kind="stop", summary=error_text))
            return RunOutcome(
                task_id=task.task_id,
                status="error",
                final_answer=error_text,
                turns_used=turn - 1,
                usage=TokenUsage(input_tokens=total_input, output_tokens=total_output),
                trace=tuple(trace),
                messages=tuple(messages),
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
            )

        results: list[ToolResult] = []
        for call in response.message.tool_calls:
            record(
                TraceEvent(
                    turn=turn,
                    kind="tool_call",
                    tool_name=call.tool_name,
                    summary=call.arguments.model_dump_json(),
                )
            )
            result = _execute_tool_call(call, workspace, test_runner)
            results.append(result)
            result_summary = (
                "ok" if result.ok else f"error({result.error_code}): {result.error_message}"
            )
            record(
                TraceEvent(
                    turn=turn,
                    kind="tool_result",
                    tool_name=call.tool_name,
                    summary=result_summary,
                )
            )

        messages.append(ToolResultMessage(results=tuple(results)))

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
    )
