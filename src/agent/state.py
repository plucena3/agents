"""Agent state definition for LangGraph."""

from typing import TypedDict, List, Dict, Any, Annotated
from langchain_core.messages import BaseMessage
import operator


class AgentState(TypedDict):
    """
    State maintained throughout agent execution.
    
    This state is passed between nodes in the LangGraph and accumulates
    information as the agent processes the user query.
    """
    # Conversation history with the LLM
    messages: Annotated[List[BaseMessage], operator.add]
    
    # Original user query
    query: str
    
    # Results from tool executions
    tool_results: List[Dict[str, Any]]
    
    # Final synthesized response
    final_response: str
    
    # User session identifier
    session_id: str
    
    # Authenticated user ID
    user_id: str
