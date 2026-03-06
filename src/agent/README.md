# LangGraph ReAct Agent

This module implements a ReAct (Reasoning + Acting) agent using LangGraph for processing stock price queries and financial document searches.

## Architecture

The agent follows a graph-based architecture with the following components:

### State (`state.py`)
- `AgentState`: TypedDict that maintains conversation history, query, tool results, and user context throughout execution

### Graph Structure (`graph.py`)
- **agent_node**: LLM reasoning and decision-making node
- **tool_node**: Tool execution node (using LangGraph's ToolNode)
- **Conditional edges**: Routes between agent and tools based on whether tool calls are needed

### Agent Logic (`agent.py`)
- **LLM Configuration**: Uses OpenAI GPT-4 with streaming enabled
- **System Prompt**: Implements ReAct pattern instructions
- **Tool Binding**: Three tools available:
  - `get_realtime_stock_price`: Current stock prices
  - `get_historical_stock_price`: Historical price data
  - `search_documents`: Knowledge base search
- **Execution Functions**:
  - `run_agent()`: Single invocation with final response
  - `stream_agent()`: Streaming responses for real-time updates

### Observability (`observability.py`)
- **Langfuse Integration**: Automatic tracing of LLM calls and tool invocations
- **Configuration**: Uses environment variables for Langfuse credentials
- **Metadata**: Captures session_id, user_id, and query context

## Usage

### Basic Usage

```python
from src.agent import run_agent

# Run agent with a query
result = await run_agent(
    query="What is the current stock price for Amazon?",
    session_id="user-session-123",
    user_id="user-456"
)

print(result["response"])
```

### Streaming Usage

```python
from src.agent import stream_agent

# Stream agent responses
async for event in stream_agent(
    query="What were Amazon's Q4 2024 stock prices?",
    session_id="user-session-123",
    user_id="user-456"
):
    if event["type"] == "tool_call":
        print(f"Calling tool: {event['tool']}")
    elif event["type"] == "content":
        print(f"Response: {event['content']}")
```

## Environment Variables

Required:
- `OPENAI_API_KEY`: OpenAI API key for LLM

Optional (for observability):
- `LANGFUSE_PUBLIC_KEY`: Langfuse public key
- `LANGFUSE_SECRET_KEY`: Langfuse secret key
- `LANGFUSE_HOST`: Langfuse host (default: https://cloud.langfuse.com)

## Agent Flow

1. User submits query
2. Agent receives query with system prompt
3. Agent reasons about what information is needed
4. Agent calls appropriate tools (stock price or document search)
5. Tools execute and return results
6. Agent synthesizes information into response
7. Response is returned to user (streaming or complete)

## Observability

When Langfuse credentials are configured, the agent automatically:
- Traces all LLM invocations
- Records tool calls and results
- Captures latency and token usage
- Associates traces with user sessions

View traces in the Langfuse dashboard at https://cloud.langfuse.com

## Testing

Run the manual test script:

```bash
python test_agent_manual.py
```

This will test basic agent functionality with a sample query.
