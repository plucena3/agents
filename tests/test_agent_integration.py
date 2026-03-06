"""Integration tests for the LangGraph agent."""

import pytest
import asyncio
import os
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime

from src.agent.agent import create_agent, run_agent, stream_agent, create_tools
from src.agent.state import AgentState


class TestAgentIntegration:
    """Integration tests for the complete agent system."""
    
    @pytest.fixture
    def mock_openai_api_key(self, monkeypatch):
        """Set up mock OpenAI API key."""
        monkeypatch.setenv("OPENAI_API_KEY", "test-api-key")
    
    @pytest.fixture
    def mock_stock_price_response(self):
        """Mock response for real-time stock price."""
        return {
            "ticker": "AMZN",
            "price": 150.25,
            "currency": "USD",
            "timestamp": datetime.now().isoformat(),
            "change": 2.50,
            "change_percent": 1.69
        }
    
    @pytest.fixture
    def mock_historical_price_response(self):
        """Mock response for historical stock prices."""
        return {
            "ticker": "AMZN",
            "start_date": "2024-10-01",
            "end_date": "2024-12-31",
            "interval": "1d",
            "data": [
                {
                    "date": "2024-10-01",
                    "open": 145.00,
                    "high": 148.00,
                    "low": 144.00,
                    "close": 147.00,
                    "volume": 5000000
                },
                {
                    "date": "2024-10-02",
                    "open": 147.00,
                    "high": 150.00,
                    "low": 146.00,
                    "close": 149.00,
                    "volume": 5200000
                }
            ],
            "summary": {
                "avg_price": 148.00,
                "min_price": 147.00,
                "max_price": 149.00,
                "total_days": 2
            }
        }
    
    @pytest.fixture
    def mock_knowledge_base_response(self):
        """Mock response for knowledge base search."""
        return {
            "results": [
                {
                    "content": "Amazon's AI business includes AWS AI services and Alexa.",
                    "source": "amazon_2024_annual_report",
                    "page": 15,
                    "relevance_score": 0.89
                }
            ],
            "query": "Amazon AI business"
        }
    
    @patch('src.agent.agent.get_llm_with_tools')
    @patch('src.tools.stock_tools.retrieve_realtime_stock_price')
    def test_agent_realtime_stock_query(
        self,
        mock_retrieve_price,
        mock_get_llm,
        mock_openai_api_key,
        mock_stock_price_response
    ):
        """Test agent with real-time stock price query (Requirement 8.1)."""
        # Setup mocks
        mock_retrieve_price.return_value = mock_stock_price_response
        
        # Create mock LLM that will call the tool
        mock_llm = Mock()
        mock_response = Mock()
        mock_response.content = "The current stock price for Amazon (AMZN) is $150.25."
        mock_response.tool_calls = []
        mock_llm.invoke.return_value = mock_response
        mock_llm.bind_tools.return_value = mock_llm
        mock_get_llm.return_value = mock_llm
        
        # Run agent
        result = asyncio.run(run_agent(
            query="What is the stock price for Amazon right now?",
            session_id="test-session",
            user_id="test-user"
        ))
        
        # Verify result
        assert result is not None
        assert "response" in result
        assert result["session_id"] == "test-session"
        assert result["user_id"] == "test-user"
    
    @patch('src.agent.agent.get_llm_with_tools')
    @patch('src.tools.stock_tools.retrieve_historical_stock_price')
    def test_agent_historical_stock_query(
        self,
        mock_retrieve_historical,
        mock_get_llm,
        mock_openai_api_key,
        mock_historical_price_response
    ):
        """Test agent with historical stock price query (Requirement 8.2)."""
        # Setup mocks
        mock_retrieve_historical.return_value = mock_historical_price_response
        
        # Create mock LLM
        mock_llm = Mock()
        mock_response = Mock()
        mock_response.content = "Amazon stock prices in Q4 2024 averaged $148.00."
        mock_response.tool_calls = []
        mock_llm.invoke.return_value = mock_response
        mock_llm.bind_tools.return_value = mock_llm
        mock_get_llm.return_value = mock_llm
        
        # Run agent
        result = asyncio.run(run_agent(
            query="What were the stock prices for Amazon in Q4 last year?",
            session_id="test-session",
            user_id="test-user"
        ))
        
        # Verify result
        assert result is not None
        assert "response" in result
    
    @patch('src.agent.agent.get_llm_with_tools')
    @patch('src.tools.stock_tools.retrieve_realtime_stock_price')
    @patch('src.tools.knowledge_base_tools.search_knowledge_base')
    def test_agent_combined_query(
        self,
        mock_search_kb,
        mock_retrieve_price,
        mock_get_llm,
        mock_openai_api_key,
        mock_stock_price_response,
        mock_knowledge_base_response
    ):
        """Test agent with query requiring both stock data and knowledge base (Requirement 8.3)."""
        # Setup mocks
        mock_retrieve_price.return_value = mock_stock_price_response
        mock_search_kb.return_value = mock_knowledge_base_response
        
        # Create mock LLM
        mock_llm = Mock()
        mock_response = Mock()
        mock_response.content = "Amazon's current stock price is $150.25. Their AI business includes AWS AI services."
        mock_response.tool_calls = []
        mock_llm.invoke.return_value = mock_response
        mock_llm.bind_tools.return_value = mock_llm
        mock_get_llm.return_value = mock_llm
        
        # Run agent
        result = asyncio.run(run_agent(
            query="I'm researching AMZN give me the current price and any relevant information about their AI business",
            session_id="test-session",
            user_id="test-user"
        ))
        
        # Verify result
        assert result is not None
        assert "response" in result
    
    def test_tool_creation(self, mock_openai_api_key):
        """Test that agent tools are created correctly."""
        tools = create_tools()
        
        # Verify we have the expected tools
        assert len(tools) == 3
        
        tool_names = [tool.name for tool in tools]
        assert "get_realtime_stock_price" in tool_names
        assert "get_historical_stock_price" in tool_names
        assert "search_documents" in tool_names
    
    @patch('src.agent.agent.get_llm_with_tools')
    @patch('src.tools.stock_tools.retrieve_realtime_stock_price')
    def test_agent_streaming_output(
        self,
        mock_retrieve_price,
        mock_get_llm,
        mock_openai_api_key,
        mock_stock_price_response
    ):
        """Test agent streaming functionality."""
        # Setup mocks
        mock_retrieve_price.return_value = mock_stock_price_response
        
        # Create mock LLM
        mock_llm = Mock()
        mock_response = Mock()
        mock_response.content = "The current stock price for Amazon is $150.25."
        mock_response.tool_calls = []
        mock_llm.invoke.return_value = mock_response
        mock_llm.bind_tools.return_value = mock_llm
        mock_get_llm.return_value = mock_llm
        
        # Collect streaming events
        events = []
        
        async def collect_events():
            async for event in stream_agent(
                query="What is the stock price for Amazon?",
                session_id="test-stream",
                user_id="test-user"
            ):
                events.append(event)
        
        asyncio.run(collect_events())
        
        # Verify we received events
        assert len(events) > 0
        
        # Verify event structure
        for event in events:
            assert "type" in event
            assert event["type"] in ["tool_call", "content"]


class TestToolSelection:
    """Tests for agent tool selection logic."""
    
    @pytest.fixture
    def mock_openai_api_key(self, monkeypatch):
        """Set up mock OpenAI API key."""
        monkeypatch.setenv("OPENAI_API_KEY", "test-api-key")
    
    def test_realtime_stock_tool_selection(self, mock_openai_api_key):
        """Test that agent selects realtime stock tool for current price queries."""
        tools = create_tools()
        
        # Find the realtime stock tool
        realtime_tool = next(t for t in tools if t.name == "get_realtime_stock_price")
        
        # Verify tool exists and has correct description
        assert realtime_tool is not None
        assert "current" in realtime_tool.description.lower() or "real-time" in realtime_tool.description.lower()
    
    def test_historical_stock_tool_selection(self, mock_openai_api_key):
        """Test that agent selects historical stock tool for past price queries."""
        tools = create_tools()
        
        # Find the historical stock tool
        historical_tool = next(t for t in tools if t.name == "get_historical_stock_price")
        
        # Verify tool exists and has correct description
        assert historical_tool is not None
        assert "historical" in historical_tool.description.lower() or "past" in historical_tool.description.lower()
    
    def test_knowledge_base_tool_selection(self, mock_openai_api_key):
        """Test that agent selects knowledge base tool for document queries."""
        tools = create_tools()
        
        # Find the knowledge base tool
        kb_tool = next(t for t in tools if t.name == "search_documents")
        
        # Verify tool exists and has correct description
        assert kb_tool is not None
        assert "search" in kb_tool.description.lower() or "document" in kb_tool.description.lower()
    
    def test_realtime_tool_invocation(self, mock_openai_api_key):
        """Test that realtime stock tool has correct structure and can be invoked."""
        tools = create_tools()
        realtime_tool = next(t for t in tools if t.name == "get_realtime_stock_price")
        
        # Verify tool structure
        assert realtime_tool.name == "get_realtime_stock_price"
        assert "ticker" in str(realtime_tool.args_schema.schema())
        assert callable(realtime_tool.func)
    
    def test_historical_tool_invocation(self, mock_openai_api_key):
        """Test that historical stock tool has correct structure and can be invoked."""
        tools = create_tools()
        historical_tool = next(t for t in tools if t.name == "get_historical_stock_price")
        
        # Verify tool structure
        assert historical_tool.name == "get_historical_stock_price"
        schema_str = str(historical_tool.args_schema.schema())
        assert "ticker" in schema_str
        assert "start_date" in schema_str
        assert "end_date" in schema_str
        assert callable(historical_tool.func)
    
    def test_knowledge_base_tool_invocation(self, mock_openai_api_key):
        """Test that knowledge base tool has correct structure and can be invoked."""
        tools = create_tools()
        kb_tool = next(t for t in tools if t.name == "search_documents")
        
        # Verify tool structure
        assert kb_tool.name == "search_documents"
        assert "query" in str(kb_tool.args_schema.schema())
        assert callable(kb_tool.func)


class TestAgentStreaming:
    """Tests for agent streaming functionality."""
    
    @pytest.fixture
    def mock_openai_api_key(self, monkeypatch):
        """Set up mock OpenAI API key."""
        monkeypatch.setenv("OPENAI_API_KEY", "test-api-key")
    
    @patch('src.agent.agent.get_llm_with_tools')
    def test_streaming_yields_events(self, mock_get_llm, mock_openai_api_key):
        """Test that streaming agent yields events."""
        # Create mock LLM
        mock_llm = Mock()
        mock_response = Mock()
        mock_response.content = "Test response"
        mock_response.tool_calls = []
        mock_llm.invoke.return_value = mock_response
        mock_llm.bind_tools.return_value = mock_llm
        mock_get_llm.return_value = mock_llm
        
        events = []
        
        async def collect_events():
            async for event in stream_agent(
                query="Test query",
                session_id="test",
                user_id="test"
            ):
                events.append(event)
        
        asyncio.run(collect_events())
        
        # Should have at least one event
        assert len(events) > 0
    
    @patch('src.agent.agent.get_llm_with_tools')
    @patch('src.tools.stock_tools.retrieve_realtime_stock_price')
    def test_streaming_tool_call_events(
        self,
        mock_retrieve_price,
        mock_get_llm,
        mock_openai_api_key
    ):
        """Test that streaming includes tool call events."""
        from langchain_core.messages import AIMessage
        
        mock_retrieve_price.return_value = {
            "ticker": "AMZN",
            "price": 150.00,
            "currency": "USD",
            "timestamp": datetime.now().isoformat(),
            "change": 0.0,
            "change_percent": 0.0
        }
        
        # Create mock LLM with tool calls
        mock_llm = Mock()
        
        # First response with tool call - use proper AIMessage
        mock_tool_response = AIMessage(
            content="",
            tool_calls=[{
                "name": "get_realtime_stock_price",
                "args": {"ticker": "AMZN"},
                "id": "call_123"
            }]
        )
        
        # Second response with final answer
        mock_final_response = AIMessage(
            content="The price is $150.00",
            tool_calls=[]
        )
        
        mock_llm.invoke.side_effect = [mock_tool_response, mock_final_response]
        mock_llm.bind_tools.return_value = mock_llm
        mock_get_llm.return_value = mock_llm
        
        events = []
        
        async def collect_events():
            async for event in stream_agent(
                query="What is Amazon's stock price?",
                session_id="test",
                user_id="test"
            ):
                events.append(event)
        
        asyncio.run(collect_events())
        
        # Should have tool call events
        tool_events = [e for e in events if e.get("type") == "tool_call"]
        assert len(tool_events) > 0
    
    @patch('src.agent.agent.get_llm_with_tools')
    def test_streaming_content_events(self, mock_get_llm, mock_openai_api_key):
        """Test that streaming includes content events."""
        # Create mock LLM
        mock_llm = Mock()
        mock_response = Mock()
        mock_response.content = "This is the final response"
        mock_response.tool_calls = []
        mock_llm.invoke.return_value = mock_response
        mock_llm.bind_tools.return_value = mock_llm
        mock_get_llm.return_value = mock_llm
        
        events = []
        
        async def collect_events():
            async for event in stream_agent(
                query="Test query",
                session_id="test",
                user_id="test"
            ):
                events.append(event)
        
        asyncio.run(collect_events())
        
        # Should have content events
        content_events = [e for e in events if e.get("type") == "content"]
        assert len(content_events) > 0
        
        # Content should be present
        assert any(e.get("content") for e in content_events)
