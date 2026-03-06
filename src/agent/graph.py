"""LangGraph graph structure and node definitions."""

import logging
from typing import Dict, Any, Literal
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from .state import AgentState

logger = logging.getLogger(__name__)


def create_agent_graph(llm_with_tools, tools):
    """
    Create the LangGraph StateGraph for the ReAct agent.
    
    The graph implements a ReAct (Reasoning + Acting) pattern where the agent:
    1. Reasons about the user query
    2. Decides which tools to use (if any)
    3. Executes tools
    4. Processes results and synthesizes a response
    
    Args:
        llm_with_tools: LLM instance with tools bound
        tools: List of tool instances
        
    Returns:
        Compiled StateGraph
    """
    # Create the graph
    workflow = StateGraph(AgentState)
    
    # Create tool node for executing tools
    tool_node = ToolNode(tools)
    
    # Add nodes
    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", tool_node)
    
    # Set entry point
    workflow.set_entry_point("agent")
    
    # Add conditional edges from agent
    workflow.add_conditional_edges(
        "agent",
        should_continue,
        {
            "continue": "tools",
            "end": END
        }
    )
    
    # Add edge from tools back to agent
    workflow.add_edge("tools", "agent")
    
    # Compile the graph
    return workflow.compile()


def agent_node(state: AgentState) -> Dict[str, Any]:
    """
    Agent reasoning node.
    
    This node invokes the LLM to reason about the current state and decide
    what action to take next (use a tool or provide final answer).
    
    Args:
        state: Current agent state
        
    Returns:
        Updated state with new messages
    """
    from .agent import get_llm_with_tools
    
    logger.info("Agent node: Processing query")
    
    # Get the LLM with tools
    llm_with_tools = get_llm_with_tools()
    
    # Invoke the LLM
    response = llm_with_tools.invoke(state["messages"])
    
    logger.info(f"Agent response type: {type(response)}")
    
    # Return updated messages
    return {"messages": [response]}


def should_continue(state: AgentState) -> Literal["continue", "end"]:
    """
    Determine whether to continue to tools or end.
    
    This is a conditional edge function that checks if the agent's last message
    contains tool calls. If yes, route to tools node. If no, end the graph.
    
    Args:
        state: Current agent state
        
    Returns:
        "continue" to execute tools, "end" to finish
    """
    messages = state["messages"]
    last_message = messages[-1]
    
    # Check if there are tool calls
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        logger.info(f"Continuing to tools: {len(last_message.tool_calls)} tool calls")
        return "continue"
    
    logger.info("Ending: No tool calls")
    return "end"
