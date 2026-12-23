Tool use (also called function calling) lets Claude call functions that you define or that Anthropic provides. Claude determines when to call a tool based on the user’s request and the tool’s description. It then returns a structured call that your application runs (client tools) or that Anthropic runs (server tools).

Here’s a minimal example using a server tool, the [Web search tool](https://docs.anthropic.com/docs/en/agents-and-tools/tool-use/web-search-tool), which Anthropic runs for you:

```
client = anthropic.Anthropic()
response = client.messages.create(
    model="claude-opus-5-6",
    max_tokens=4096,
    tools=[{"type": "web_search_20260209", "name": "web_search"}],
    messages=[{"role": "user", "content": "What is the latest on the Mars rover?"}],
)
print(response.content)
```

Claude runs the search on Anthropic’s infrastructure and returns the cited results in the same response. To have Claude call a function that you define, pass a tool with an `input_schema`, then run the call when Claude returns a `tool_use` block. The [client tool example](#how-tool-use-works) shows that round trip end to end. Learn more about [defining tools](https://docs.anthropic.com/docs/en/agents-and-tools/tool-use/define-tools) and [handling tool calls](https://docs.anthropic.com/docs/en/agents-and-tools/tool-use/handle-tool-calls).

## How tool use works

Tools differ primarily by where the code runs. **Client tools** (including user-defined tools and tools with Anthropic-defined schemas, such as `bash` and `text_editor`) run in your application. Claude responds with `stop_reason: "tool_use"` and one or more `tool_use` blocks. Your code runs the operation and sends back a `tool_result`. **Server tools** (such as `web_search`, `web_fetch`, `code_execution`, and `tool_search`) run on Anthropic’s infrastructure: you see the results directly without handling execution, unless Claude calls the tool in the same group of parallel tool calls as one of your client tools (see [Stop reasons and fallback](https://docs.anthropic.com/docs/en/build-with-claude/handling-stop-reasons#tool-use)).

Here’s that round trip in full for a client tool. The first request defines a `get_weather` tool, and Claude answers the question by calling it: the response carries a `tool_use` block, your code runs the lookup, and a second request sends the result back in a `tool_result` block so Claude can reply with the answer.

```
client = anthropic.Anthropic()

tools = [
    {
        "name": "get_weather",
        "description": "Get the current weather for a given location.",
        "input_schema": {
            "type": "object",
            "properties": {
                "location": {
                    "type": "string",
                    "description": "City and state, e.g. San Francisco, CA",
                }
            },
            "required": ["location"],
        },
    }
]
messages = [{"role": "user", "content": "What's the weather in San Francisco?"}]

# Claude replies with a tool_use block naming the tool and its arguments.
response = client.messages.create(
    model="claude-opus-5-6",
    max_tokens=1024,
    tools=tools,
    # Ask for at most one tool call in each turn.
    tool_choice={"type": "auto", "disable_parallel_tool_use": True},
    messages=messages,
)
tool_use = next(block for block in response.content if block.type == "tool_use")
print(f"Claude called {tool_use.name} with {json.dumps(tool_use.input)}")

# Run the tool, then send the result back in a tool_result block.
weather = "15 degrees Celsius, partly cloudy"  # your weather lookup goes here
messages += [
    {"role": "assistant", "content": response.content},
    {
        "role": "user",
        "content": [
            {"type": "tool_result", "tool_use_id": tool_use.id, "content": weather}
        ],
    },
]
followup = client.messages.create(
    model="claude-opus-5-6",
    max_tokens=1024,
    tools=tools,
    tool_choice={"type": "auto", "disable_parallel_tool_use": True},
    messages=messages,
)

# Claude uses the result to answer the original question.
final_text = next(block for block in followup.content if block.type == "text")
print(final_text.text)
```

```
Claude called get_weather with {"location": "San Francisco, CA"}
The current weather in San Francisco is 15 degrees Celsius with partly cloudy skies.
```

[Handle tool calls](https://docs.anthropic.com/docs/en/agents-and-tools/tool-use/handle-tool-calls) covers each step in detail, including result formatting and error signaling; [Parallel tool use](https://docs.anthropic.com/docs/en/agents-and-tools/tool-use/parallel-tool-use) covers responses that call several tools at once. To skip writing this round trip yourself, use the [tool runner](https://docs.anthropic.com/docs/en/agents-and-tools/tool-use/tool-runner): the SDK runs your tools and sends the results back automatically.

For the full conceptual model including the agentic loop and when to choose each approach, see [How tool use works](https://docs.anthropic.com/docs/en/agents-and-tools/tool-use/how-tool-use-works).

To connect to Model Context Protocol (MCP) servers, see the [MCP connector](https://docs.anthropic.com/docs/en/agents-and-tools/mcp-connector). To build your own MCP client, see the Model Context Protocol guide to [building an MCP client](https://modelcontextprotocol.io/docs/develop/build-client).

## When Claude uses tools

With the default `tool_choice` of `{"type": "auto"}`, Claude determines on each turn whether to call a tool or respond directly. It calls a tool when the request maps to that tool’s described capability and the answer isn’t already in context. It responds directly for stable knowledge, creative tasks, and conversational turns.

This boundary is steerable through your system prompt. If Claude isn’t calling tools when you expect, a light instruction such as `"Use the tools to investigate before responding."` increases tool use. A stronger form such as `"Always call a tool first before responding."` pushes further. Conversely, `"Use your judgment about whether to call a tool or respond directly."` keeps triggering behavior conservative.

To require a tool call rather than rely on prompting, set [`tool_choice`](https://docs.anthropic.com/docs/en/agents-and-tools/tool-use/define-tools#forcing-tool-use).

> [!note] Note
> **Follow your schema with strict tool use**
> 
> Add `strict: true` to your custom tool definitions to make Claude’s tool calls follow your schema. See [Strict tool use](https://docs.anthropic.com/docs/en/agents-and-tools/tool-use/strict-tool-use).

Each server tool’s page describes its own trigger boundary in more detail.

## Choose a tool

For `type` strings, versions, and beta headers, see [Tool reference](https://docs.anthropic.com/docs/en/agents-and-tools/tool-use/tool-reference).

### Your own tools

For tools you define, you write the schema and your application runs each call.

### Anthropic-schema client tools

Anthropic publishes the schema and trains Claude on it. Your application still runs each call and returns the `tool_result`.

### Server tools

Server tools run on Anthropic’s infrastructure, with no handler code in your application. See [Server tools](https://docs.anthropic.com/docs/en/agents-and-tools/tool-use/server-tools) for the mechanics they share.

> [!note] Note
> [Claude Managed Agents](https://docs.anthropic.com/docs/en/managed-agents/overview) provides a built-in toolset that Claude uses autonomously within a session. For that toolset and the Managed Agents way to add custom tools, see its [Tools](https://docs.anthropic.com/docs/en/managed-agents/tools) page.

## Pricing

Tool use requests are priced based on:

1. The total number of input tokens sent to the model (including in the `tools` parameter).
2. The number of output tokens generated.
3. For server-side tools, additional usage-based pricing (for example, web search charges per search performed).

Client-side tools are priced the same as any other Claude API request, although server-side tools can incur additional charges based on their specific usage.

The additional tokens from tool use come from:

- The `tools` parameter in API requests (tool names, descriptions, and schemas)
- `tool_use` content blocks in API requests and responses
- `tool_result` content blocks in API requests

When you use `tools`, the API also automatically includes a special system prompt for the model that enables tool use. The following table lists the number of tool use tokens that each model requires (excluding the additional tokens listed earlier). The table assumes that you provide at least one tool. If you provide no `tools`, a tool choice of `none` uses 0 additional system prompt tokens.

<table><thead><tr><th>Model</th><th colspan="2">Tool use system prompt tokens</th></tr><tr><th>Name</th><th>Tool choice</th><th>Token count</th></tr></thead><tbody><tr><td rowspan="1"><p><a href="https://docs.anthropic.com/docs/en/models/opus-5-6/overview">Claude Opus 5.6</a> For long-running agentic coding and knowledge work</p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>285 <small>tokens</small></p></td></tr><tr><td rowspan="1"><p><a href="https://docs.anthropic.com/docs/en/models/sonnet-5-6/overview">Claude Sonnet 5.6</a> The best combination of speed and intelligence</p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>285 <small>tokens</small></p></td></tr><tr><td rowspan="2"><p><a href="https://docs.anthropic.com/docs/en/models/haiku-5-5/overview">Claude Haiku 5.5</a> For high-volume, latency-sensitive tasks such as classification, extraction, and routing</p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>286 <small>tokens</small></p></td></tr><tr><td><p><code>any</code>, <code>tool</code></p></td><td><p>406 <small>tokens</small></p></td></tr></tbody><tbody><tr><th colspan="3"><p>Additional models</p></th></tr></tbody><tbody><tr><td rowspan="1"><p><a href="https://docs.anthropic.com/docs/en/models/opus-5-5/overview">Claude Opus 5.5</a></p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>286 <small>tokens</small></p></td></tr><tr><td rowspan="2"><p><a href="https://docs.anthropic.com/docs/en/models/opus-5/overview">Claude Opus 5</a></p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>286 <small>tokens</small></p></td></tr><tr><td><p><code>any</code>, <code>tool</code></p></td><td><p>406 <small>tokens</small></p></td></tr><tr><td rowspan="2"><p><a href="https://docs.anthropic.com/docs/en/models/opus-4-8/overview">Claude Opus 4.8</a></p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>290 <small>tokens</small></p></td></tr><tr><td><p><code>any</code>, <code>tool</code></p></td><td><p>410 <small>tokens</small></p></td></tr><tr><td rowspan="2"><p><a href="https://docs.anthropic.com/docs/en/models/opus-4-7/overview">Claude Opus 4.7</a></p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>675 <small>tokens</small></p></td></tr><tr><td><p><code>any</code>, <code>tool</code></p></td><td><p>804 <small>tokens</small></p></td></tr><tr><td rowspan="2"><p><a href="https://docs.anthropic.com/docs/en/models/opus-4-6/overview">Claude Opus 4.6</a></p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>497 <small>tokens</small></p></td></tr><tr><td><p><code>any</code>, <code>tool</code></p></td><td><p>589 <small>tokens</small></p></td></tr><tr><td rowspan="2"><p><a href="https://docs.anthropic.com/docs/en/models/opus-4-5/overview">Claude Opus 4.5</a></p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>496 <small>tokens</small></p></td></tr><tr><td><p><code>any</code>, <code>tool</code></p></td><td><p>588 <small>tokens</small></p></td></tr><tr><td rowspan="2"><p>Claude Opus 4.1</p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>313 <small>tokens</small></p></td></tr><tr><td><p><code>any</code>, <code>tool</code></p></td><td><p>315 <small>tokens</small></p></td></tr><tr><td rowspan="2"><p>Claude Opus 4</p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>313 <small>tokens</small></p></td></tr><tr><td><p><code>any</code>, <code>tool</code></p></td><td><p>315 <small>tokens</small></p></td></tr><tr><td rowspan="1"><p><a href="https://docs.anthropic.com/docs/en/models/sonnet-5-5/overview">Claude Sonnet 5.5</a></p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>286 <small>tokens</small></p></td></tr><tr><td rowspan="2"><p><a href="https://docs.anthropic.com/docs/en/models/sonnet-5/overview">Claude Sonnet 5</a></p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>354 <small>tokens</small></p></td></tr><tr><td><p><code>any</code>, <code>tool</code></p></td><td><p>474 <small>tokens</small></p></td></tr><tr><td rowspan="2"><p><a href="https://docs.anthropic.com/docs/en/models/sonnet-4-6/overview">Claude Sonnet 4.6</a></p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>497 <small>tokens</small></p></td></tr><tr><td><p><code>any</code>, <code>tool</code></p></td><td><p>589 <small>tokens</small></p></td></tr><tr><td rowspan="2"><p>Claude Sonnet 4.5</p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>496 <small>tokens</small></p></td></tr><tr><td><p><code>any</code>, <code>tool</code></p></td><td><p>588 <small>tokens</small></p></td></tr><tr><td rowspan="2"><p>Claude Sonnet 4</p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>313 <small>tokens</small></p></td></tr><tr><td><p><code>any</code>, <code>tool</code></p></td><td><p>315 <small>tokens</small></p></td></tr><tr><td rowspan="2"><p><a href="https://docs.anthropic.com/docs/en/models/haiku-4-5/overview">Claude Haiku 4.5</a></p></td><td><p><code>auto</code>, <code>none</code></p></td><td><p>496 <small>tokens</small></p></td></tr><tr><td><p><code>any</code>, <code>tool</code></p></td><td><p>588 <small>tokens</small></p></td></tr></tbody></table>

These token counts are added to your normal input and output tokens to calculate the total cost of a request.

See the [All models](https://docs.anthropic.com/docs/en/models/overview#all-models) table for current per-model prices.

When you send a tool use prompt, like any other API request, the response includes both input and output token counts in the reported `usage` metrics.

Some server tools add usage-based charges on top of tokens: see [Web search tool usage and pricing](https://docs.anthropic.com/docs/en/agents-and-tools/tool-use/web-search-tool#usage-and-pricing) and [Code execution tool usage and pricing](https://docs.anthropic.com/docs/en/agents-and-tools/tool-use/code-execution-tool#usage-and-pricing) for their rates.