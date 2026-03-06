"""Main agent implementation with LLM configuration and tool binding."""

import os
import logging
from typing import List, Dict, Any
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, SystemMessage

from ..tools.stock_tools import retrieve_realtime_stock_price, retrieve_historical_stock_price
from ..tools.knowledge_base_tools import search_knowledge_base
from .state import AgentState
from .graph import create_agent_graph
from .observability import create_langfuse_config

logger = logging.getLogger(__name__)

# System prompt for ReAct pattern
SYSTEM_PROMPT = """You are a helpful financial assistant that can provide stock price information and answer questions about Amazon's business using financial documents.

You have access to the following tools:
1. retrieve_realtime_stock_price: Get current stock price for a ticker symbol
2. retrieve_historical_stock_price: Get historical stock prices for a date range
3. search_knowledge_base: Search Amazon financial documents for information

When answering questions:
- Use the appropriate tools to gather information
- For stock prices, use the stock tools with the correct ticker symbol (e.g., AMZN for Amazon)
- For questions about Amazon's business, financials, or strategy, search the knowledge base
- Combine information from multiple sources when needed
- Provide clear, concise answers with relevant data
- If you encounter errors from tools, explain them to the user

Always think step by step:
1. Understand what the user is asking
2. Determine which tools you need to use
3. Execute the tools
4. Synthesize the information into a helpful response
"""


# Global LLM instance
_llm_with_tools = None


def create_tools() -> List:
    """
    Create and configure agent tools.
    
    Wraps the tool functions with LangChain's @tool decorator to make them
    compatible with the agent.
    
    Returns:
        List of configured tools
    """
    
    @tool
    def get_realtime_stock_price(ticker: str) -> Dict[str, Any]:
        """
        Get the current real-time stock price for a ticker symbol.
        
        Use this tool when the user asks for current, latest, or real-time stock prices.
        
        Args:
            ticker: Stock ticker symbol (e.g., 'AMZN' for Amazon, 'AAPL' for Apple)
            
        Returns:
            Dictionary with price, change, change_percent, currency, and timestamp
        """
        return retrieve_realtime_stock_price(ticker)
    
    @tool
    def get_historical_stock_price(
        ticker: str,
        start_date: str,
        end_date: str,
        interval: str = "1d"
    ) -> Dict[str, Any]:
        """
        Get historical stock prices for a ticker symbol over a date range.
        
        Use this tool when the user asks for past stock prices, historical data,
        or prices for a specific time period.
        
        Args:
            ticker: Stock ticker symbol (e.g., 'AMZN' for Amazon)
            start_date: Start date in YYYY-MM-DD format (e.g., '2024-10-01')
            end_date: End date in YYYY-MM-DD format (e.g., '2024-12-31')
            interval: Data interval - '1d' for daily, '1wk' for weekly, '1mo' for monthly
            
        Returns:
            Dictionary with historical data points and summary statistics
        """
        return retrieve_historical_stock_price(ticker, start_date, end_date, interval)
    
    @tool
    def search_documents(query: str, top_k: int = 3) -> Dict[str, Any]:
        """
        Search Amazon financial documents for relevant information.
        
        Use this tool when the user asks about:
        - Amazon's business strategy, operations, or initiatives
        - Financial metrics, earnings, or revenue
        - Analyst predictions or forecasts
        - Company information from annual reports or earnings releases
        - Any information that would be in financial documents
        
        Args:
            query: Search query describing what information to find
            top_k: Number of relevant results to return (default: 3)
            
        Returns:
            Dictionary with search results including content, source, page, and relevance score
        """
        return search_knowledge_base(query, top_k)
    
    return [get_realtime_stock_price, get_historical_stock_price, search_documents]


def get_llm_with_tools():
    """
    Get or create the LLM instance with tools bound.
    
    Returns:
        ChatOpenAI instance with tools bound
    """
    global _llm_with_tools
    
    if _llm_with_tools is None:
        # Get API key from environment
        openai_api_key = os.getenv("OPENAI_API_KEY")
        if not openai_api_key:
            raise ValueError("OPENAI_API_KEY environment variable not set")
        
        # Create LLM
        llm = ChatOpenAI(
            model="gpt-4",
            temperature=0,
            openai_api_key=openai_api_key,
            streaming=True
        )
        
        # Create tools
        tools = create_tools()
        
        # Bind tools to LLM
        _llm_with_tools = llm.bind_tools(tools)
        
        logger.info("Initialized LLM with tools")
    
    return _llm_with_tools


def create_agent():
    """
    Create the complete LangGraph agent.
    
    This function initializes the LLM, binds tools, and creates the graph structure.
    
    Returns:
        Compiled LangGraph agent
    """
    logger.info("Creating agent")
    
    # Get LLM with tools
    llm_with_tools = get_llm_with_tools()
    
    # Create tools list
    tools = create_tools()
    
    # Create and return the graph
    agent = create_agent_graph(llm_with_tools, tools)
    
    logger.info("Agent created successfully")
    return agent


async def run_agent(
    query: str,
    session_id: str = "default",
    user_id: str = "default"
) -> Dict[str, Any]:
    """
    Run the agent with a user query.
    
    Args:
        query: User's question or request
        session_id: Session identifier for tracking
        user_id: User identifier from authentication
        
    Returns:
        Dictionary with the agent's response
    """
    logger.info(f"Running agent for query: {query}")
    
    # Create agent
    agent = create_agent()
    
    # Initialize state
    initial_state = {
        "messages": [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=query)
        ],
        "query": query,
        "tool_results": [],
        "final_response": "",
        "session_id": session_id,
        "user_id": user_id
    }
    
    # Create Langfuse config for observability
    langfuse_config = create_langfuse_config(
        session_id=session_id,
        user_id=user_id,
        metadata={"query": query}
    )
    
    # Run agent with Langfuse tracing
    result = await agent.ainvoke(initial_state, config=langfuse_config)
    
    # Extract final response
    final_message = result["messages"][-1]
    final_response = final_message.content if hasattr(final_message, "content") else str(final_message)
    
    return {
        "response": final_response,
        "session_id": session_id,
        "user_id": user_id
    }


async def stream_agent(
    query: str,
    session_id: str = "default",
    user_id: str = "default"
):
    """
    Stream agent responses as they are generated.
    
    This is the main function for streaming responses to users.
    
    Args:
        query: User's question or request
        session_id: Session identifier for tracking
        user_id: User identifier from authentication
        
    Yields:
        Dictionary events with type and content
    """
    logger.info(f"Streaming agent for query: {query}")
    
    # Create agent
    agent = create_agent()
    
    # Initialize state
    initial_state = {
        "messages": [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=query)
        ],
        "query": query,
        "tool_results": [],
        "final_response": "",
        "session_id": session_id,
        "user_id": user_id
    }
    
    # Create Langfuse config for observability
    langfuse_config = create_langfuse_config(
        session_id=session_id,
        user_id=user_id,
        metadata={"query": query}
    )
    
    # Stream agent execution with Langfuse tracing
    async for event in agent.astream(initial_state, config=langfuse_config, stream_mode="values"):
        # Get the last message
        if "messages" in event and event["messages"]:
            last_message = event["messages"][-1]
            
            # Yield different event types based on message type
            if hasattr(last_message, "tool_calls") and last_message.tool_calls:
                # Tool call event
                for tool_call in last_message.tool_calls:
                    yield {
                        "type": "tool_call",
                        "tool": tool_call.get("name", "unknown"),
                        "args": tool_call.get("args", {})
                    }
            elif hasattr(last_message, "content") and last_message.content:
                # Content event (could be final response or intermediate)
                yield {
                    "type": "content",
                    "content": last_message.content
                }
