import json
import re
from typing import cast

import httpx
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError

from src.schemas import (
    AssistantMessage,
    ConversationMessage,
    EditFileRequest,
    ListFilesRequest,
    ModelRequest,
    ModelResponse,
    ReadFileRequest,
    RunTestsRequest,
    StopReason,
    TokenUsage,
    ToolCall,
    ToolCallInput,
    ToolName,
    ToolResultMessage,
    UserMessage,
)


class _WireFunctionCall(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: ToolName
    arguments: str | dict[str, object]


class _WireToolCall(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    function: _WireFunctionCall


class _WireMessage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    content: str | None = None
    tool_calls: tuple[_WireToolCall, ...] = ()


class _WireChoice(BaseModel):
    model_config = ConfigDict(extra="ignore")

    finish_reason: str | None = None
    message: _WireMessage


class _WireUsage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    prompt_tokens: int = 0
    completion_tokens: int = 0


class _WireChatResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    choices: list[_WireChoice] = Field(min_length=1)
    usage: _WireUsage = Field(default_factory=_WireUsage)


def _parse_tool_arguments(name: ToolName, raw_args: str | dict[str, object]) -> ToolCallInput:
    raw_json = raw_args if isinstance(raw_args, str) else json.dumps(raw_args)
    if name == "list_files":
        return ListFilesRequest.model_validate_json(raw_json)
    if name == "read_file":
        return ReadFileRequest.model_validate_json(raw_json)
    if name == "edit_file":
        return EditFileRequest.model_validate_json(raw_json)
    return RunTestsRequest.model_validate_json(raw_json)


def _serialize_message(msg: ConversationMessage) -> list[dict[str, object]]:
    if isinstance(msg, UserMessage):
        return [{"role": "user", "content": msg.content}]
    if isinstance(msg, AssistantMessage):
        payload: dict[str, object] = {"role": "assistant", "content": msg.text}
        if msg.tool_calls:
            payload["tool_calls"] = [
                {
                    "id": tc.call_id,
                    "type": "function",
                    "function": {
                        "name": tc.tool_name,
                        "arguments": tc.arguments.model_dump_json(),
                    },
                }
                for tc in msg.tool_calls
            ]
        return [payload]
    assert isinstance(msg, ToolResultMessage)
    return [
        {
            "role": "tool",
            "tool_call_id": res.call_id,
            "content": res.model_dump_json(),
        }
        for res in msg.results
    ]


def _map_stop_reason(finish_reason: str | None, has_tool_calls: bool) -> StopReason:
    if has_tool_calls or finish_reason == "tool_calls":
        return "tool_use"
    if finish_reason == "length":
        return "max_tokens"
    return "end_turn"


_TOOL_CALL_TAG_BLOCK_RE = re.compile(
    r"<tool_call>\s*(.*?)\s*</tool_call>", re.IGNORECASE | re.DOTALL
)
_JSON_FENCE_BLOCK_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.IGNORECASE | re.DOTALL)


class _FallbackToolPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: ToolName
    arguments: str | dict[str, object]


def _decode_json_objects(text: str) -> list[object]:
    cleaned = text.strip()
    if not cleaned or not (cleaned.startswith("{") or cleaned.startswith("[")):
        return []
    decoder = json.JSONDecoder()
    items: list[object] = []
    idx = 0
    length = len(cleaned)
    while idx < length:
        while idx < length and cleaned[idx].isspace():
            idx += 1
        if idx >= length:
            break
        try:
            obj, end_idx = decoder.raw_decode(cleaned, idx)
        except json.JSONDecodeError:
            return []
        if isinstance(obj, list):
            items.extend(cast(list[object], obj))
        else:
            items.append(obj)
        idx = end_idx
    return items


def _decode_embedded_json_objects(text: str) -> list[object]:
    decoder = json.JSONDecoder()
    items: list[object] = []
    idx = 0
    length = len(text)
    while idx < length:
        brace = text.find("{", idx)
        if brace == -1:
            break
        try:
            obj, end_idx = decoder.raw_decode(text, brace)
        except json.JSONDecodeError:
            idx = brace + 1
            continue
        if isinstance(obj, dict):
            items.append(cast(dict[str, object], obj))
        idx = end_idx
    return items


def _extract_fallback_tool_calls(
    content: str,
    allowed_tools: set[ToolName],
) -> tuple[ToolCall, ...]:
    if not allowed_tools:
        return ()

    stripped = content.strip()
    if not stripped:
        return ()

    raw_items: list[object] = []
    tag_blocks = _TOOL_CALL_TAG_BLOCK_RE.findall(stripped)
    fence_blocks = _JSON_FENCE_BLOCK_RE.findall(stripped)

    if tag_blocks:
        for block in tag_blocks:
            raw_items.extend(_decode_json_objects(block))
    elif fence_blocks:
        for block in fence_blocks:
            raw_items.extend(_decode_json_objects(block))
    else:
        raw_items.extend(_decode_json_objects(stripped))

    if not raw_items:
        raw_items.extend(_decode_embedded_json_objects(stripped))

    if not raw_items:
        return ()

    calls: list[ToolCall] = []
    for i, item in enumerate(raw_items, start=1):
        try:
            parsed = _FallbackToolPayload.model_validate(item)
            if parsed.name not in allowed_tools:
                return ()
            args = _parse_tool_arguments(parsed.name, parsed.arguments)
        except (ValidationError, ValueError):
            return ()
        calls.append(ToolCall(call_id=f"fallback_call_{i}", tool_name=parsed.name, arguments=args))
    return tuple(calls)


class OpenAICompatibleModelClient:
    """OpenAI-compatible /chat/completions ModelClient (Ollama, vLLM, LM Studio, OpenAI)."""

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: SecretStr | None = None,
        *,
        timeout_seconds: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    async def complete(self, request: ModelRequest) -> ModelResponse:
        messages: list[dict[str, object]] = [{"role": "system", "content": request.system_prompt}]
        for msg in request.messages:
            messages.extend(_serialize_message(msg))

        body: dict[str, object] = {
            "model": self.model,
            "messages": messages,
            "temperature": request.temperature,
            "max_tokens": request.max_output_tokens,
        }
        if request.seed is not None:
            body["seed"] = request.seed
        if request.tools:
            body["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": spec.name,
                        "description": spec.description,
                        "parameters": spec.input_schema,
                    },
                }
                for spec in request.tools
            ]

        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self._api_key is not None and self._api_key.get_secret_value():
            headers["Authorization"] = f"Bearer {self._api_key.get_secret_value()}"

        async with httpx.AsyncClient(
            timeout=self._timeout_seconds,
            transport=self._transport,
        ) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                content=json.dumps(body),
            )
            resp.raise_for_status()
            wire = _WireChatResponse.model_validate_json(resp.content)

        choice = wire.choices[0]
        tool_calls = tuple(
            ToolCall(
                call_id=tc.id,
                tool_name=tc.function.name,
                arguments=_parse_tool_arguments(tc.function.name, tc.function.arguments),
            )
            for tc in choice.message.tool_calls
        )
        content_text = choice.message.content or ""
        if not tool_calls and request.tools:
            allowed: set[ToolName] = {spec.name for spec in request.tools}
            fallback_calls = _extract_fallback_tool_calls(content_text, allowed)
            if fallback_calls:
                tool_calls = fallback_calls
                content_text = ""

        assistant = AssistantMessage(
            text=content_text,
            tool_calls=tool_calls,
        )
        return ModelResponse(
            message=assistant,
            stop_reason=_map_stop_reason(choice.finish_reason, bool(tool_calls)),
            usage=TokenUsage(
                input_tokens=wire.usage.prompt_tokens,
                output_tokens=wire.usage.completion_tokens,
            ),
        )
