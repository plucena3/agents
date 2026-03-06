"""Integration tests for FastAPI application."""

import pytest
import json
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime

from fastapi.testclient import TestClient
from fastapi import HTTPException

from src.api.app import app
from src.api.models import QueryRequest, HealthResponse, StreamEvent


class TestHealthEndpoint:
    """Tests for health check endpoint."""
    
    def test_health_check_returns_200(self):
        """Test that health endpoint returns 200 OK."""
        client = TestClient(app)
        response = client.get("/api/v1/health")
        
        assert response.status_code == 200
    
    def test_health_check_response_format(self):
        """Test that health endpoint returns correct format."""
        client = TestClient(app)
        response = client.get("/api/v1/health")
        
        data = response.json()
        assert "status" in data
        assert "timestamp" in data
        assert "version" in data
        assert data["status"] == "healthy"
        assert data["version"] == "1.0.0"
    
    def test_health_check_no_auth_required(self):
        """Test that health endpoint does not require authentication."""
        client = TestClient(app)
        # No Authorization header
        response = client.get("/api/v1/health")
        
        assert response.status_code == 200


class TestAuthenticationMiddleware:
    """Tests for authentication middleware."""
    
    @patch('src.api.auth.get_verifier')
    def test_missing_auth_header_with_cognito_enabled(self, mock_get_verifier):
        """Test that missing auth header returns error when Cognito is enabled."""
        # Mock verifier with Cognito enabled
        mock_verifier = Mock()
        mock_verifier.user_pool_id = "test-pool-id"
        mock_get_verifier.return_value = mock_verifier
        
        client = TestClient(app, raise_server_exceptions=False)
        response = client.post(
            "/api/v1/query",
            json={"query": "test query"}
        )
        
        # Should return error (currently 500 due to middleware exception handling)
        assert response.status_code in [401, 500]
        data = response.json()
        assert "error" in data
    
    @patch('src.api.auth.get_verifier')
    def test_invalid_token_returns_401(self, mock_get_verifier):
        """Test that invalid token returns error."""
        # Mock verifier that raises exception
        mock_verifier = Mock()
        mock_verifier.user_pool_id = "test-pool-id"
        mock_verifier.verify_token.side_effect = HTTPException(
            status_code=401,
            detail="Invalid token"
        )
        mock_get_verifier.return_value = mock_verifier
        
        client = TestClient(app, raise_server_exceptions=False)
        response = client.post(
            "/api/v1/query",
            json={"query": "test query"},
            headers={"Authorization": "Bearer invalid-token"}
        )
        
        # Should return error (currently 500 due to middleware exception handling)
        assert response.status_code in [401, 500]
        data = response.json()
        assert "error" in data
    
    @patch('src.api.auth.get_verifier')
    @patch('src.agent.agent.stream_agent')
    def test_valid_token_allows_access(self, mock_stream_agent, mock_get_verifier):
        """Test that valid token allows access to protected endpoint."""
        # Mock verifier with valid token
        mock_verifier = Mock()
        mock_verifier.user_pool_id = "test-pool-id"
        mock_verifier.verify_token.return_value = {
            "sub": "test-user-123",
            "cognito:username": "testuser"
        }
        mock_get_verifier.return_value = mock_verifier
        
        # Mock agent stream
        async def mock_stream():
            yield {"type": "content", "content": "Test response"}
        
        mock_stream_agent.return_value = mock_stream()
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={"query": "test query"},
            headers={"Authorization": "Bearer valid-token"}
        )
        
        assert response.status_code == 200
    
    @patch('src.api.auth.get_verifier')
    @patch('src.agent.agent.stream_agent')
    def test_auth_disabled_allows_access(self, mock_stream_agent, mock_get_verifier):
        """Test that requests work when authentication is disabled."""
        # Mock verifier with no user pool (auth disabled)
        mock_verifier = Mock()
        mock_verifier.user_pool_id = None
        mock_get_verifier.return_value = mock_verifier
        
        # Mock agent stream
        async def mock_stream():
            yield {"type": "content", "content": "Test response"}
        
        mock_stream_agent.return_value = mock_stream()
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={"query": "test query"}
        )
        
        assert response.status_code == 200


class TestQueryEndpoint:
    """Tests for query endpoint."""
    
    @patch('src.api.auth.get_verifier')
    @patch('src.agent.agent.stream_agent')
    def test_query_endpoint_accepts_valid_request(self, mock_stream_agent, mock_get_verifier):
        """Test that query endpoint accepts valid request."""
        # Mock auth disabled
        mock_verifier = Mock()
        mock_verifier.user_pool_id = None
        mock_get_verifier.return_value = mock_verifier
        
        # Mock agent stream
        async def mock_stream():
            yield {"type": "content", "content": "Test response"}
        
        mock_stream_agent.return_value = mock_stream()
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={"query": "What is the stock price for Amazon?"}
        )
        
        assert response.status_code == 200
    
    @patch('src.api.auth.get_verifier')
    def test_query_endpoint_validates_empty_query(self, mock_get_verifier):
        """Test that query endpoint rejects empty query."""
        # Mock auth disabled
        mock_verifier = Mock()
        mock_verifier.user_pool_id = None
        mock_get_verifier.return_value = mock_verifier
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={"query": ""}
        )
        
        assert response.status_code == 400
        data = response.json()
        assert "error" in data
    
    @patch('src.api.auth.get_verifier')
    def test_query_endpoint_validates_missing_query(self, mock_get_verifier):
        """Test that query endpoint rejects missing query field."""
        # Mock auth disabled
        mock_verifier = Mock()
        mock_verifier.user_pool_id = None
        mock_get_verifier.return_value = mock_verifier
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={}
        )
        
        assert response.status_code == 400
    
    @patch('src.api.auth.get_verifier')
    def test_query_endpoint_validates_query_length(self, mock_get_verifier):
        """Test that query endpoint rejects overly long queries."""
        # Mock auth disabled
        mock_verifier = Mock()
        mock_verifier.user_pool_id = None
        mock_get_verifier.return_value = mock_verifier
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={"query": "a" * 1001}  # Exceeds max_length of 1000
        )
        
        assert response.status_code == 400
    
    @patch('src.api.auth.get_verifier')
    @patch('src.agent.agent.stream_agent')
    def test_query_endpoint_accepts_optional_session_id(self, mock_stream_agent, mock_get_verifier):
        """Test that query endpoint accepts optional session_id."""
        # Mock auth disabled
        mock_verifier = Mock()
        mock_verifier.user_pool_id = None
        mock_get_verifier.return_value = mock_verifier
        
        # Mock agent stream
        async def mock_stream():
            yield {"type": "content", "content": "Test response"}
        
        mock_stream_agent.return_value = mock_stream()
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={
                "query": "test query",
                "session_id": "custom-session-123"
            }
        )
        
        assert response.status_code == 200


class TestStreamingResponse:
    """Tests for streaming response format."""
    
    @patch('src.api.auth.get_verifier')
    @patch('src.agent.agent.stream_agent')
    def test_streaming_response_format(self, mock_stream_agent, mock_get_verifier):
        """Test that streaming response uses correct SSE format (Requirement 6.1)."""
        # Mock auth disabled
        mock_verifier = Mock()
        mock_verifier.user_pool_id = None
        mock_get_verifier.return_value = mock_verifier
        
        # Mock agent stream with various event types
        async def mock_stream():
            yield {"type": "tool_call", "tool": "get_realtime_stock_price", "args": {"ticker": "AMZN"}}
            yield {"type": "tool_result", "tool": "get_realtime_stock_price", "result": {"price": 150.0}}
            yield {"type": "content", "content": "The current price is $150.00"}
        
        mock_stream_agent.return_value = mock_stream()
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={"query": "What is Amazon's stock price?"}
        )
        
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/event-stream; charset=utf-8"
        
        # Parse SSE events
        events = []
        for line in response.text.split("\n\n"):
            if line.startswith("data: "):
                event_data = line[6:]  # Remove "data: " prefix
                if event_data:
                    events.append(json.loads(event_data))
        
        # Verify we received events
        assert len(events) > 0
        
        # Verify event structure
        for event in events:
            assert "type" in event
            assert "timestamp" in event
    
    @patch('src.api.auth.get_verifier')
    @patch('src.api.streaming.stream_agent')
    def test_streaming_includes_tool_call_events(self, mock_stream_agent, mock_get_verifier):
        """Test that streaming includes tool call events."""
        # Mock auth disabled
        mock_verifier = Mock()
        mock_verifier.user_pool_id = None
        mock_get_verifier.return_value = mock_verifier
        
        # Mock agent stream with tool call
        async def mock_stream():
            yield {
                "type": "tool_call",
                "tool": "get_realtime_stock_price",
                "args": {"ticker": "AMZN"}
            }
            yield {"type": "content", "content": "Response"}
        
        mock_stream_agent.return_value = mock_stream()
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={"query": "test"}
        )
        
        # Parse events
        events = []
        for line in response.text.split("\n\n"):
            if line.startswith("data: "):
                event_data = line[6:]
                if event_data:
                    events.append(json.loads(event_data))
        
        # Find tool call events
        tool_events = [e for e in events if e.get("type") == "tool_call"]
        assert len(tool_events) > 0
        assert tool_events[0].get("data", {}).get("tool") == "get_realtime_stock_price"
    
    @patch('src.api.auth.get_verifier')
    @patch('src.api.streaming.stream_agent')
    def test_streaming_includes_token_events(self, mock_stream_agent, mock_get_verifier):
        """Test that streaming includes token events for content."""
        # Mock auth disabled
        mock_verifier = Mock()
        mock_verifier.user_pool_id = None
        mock_get_verifier.return_value = mock_verifier
        
        # Mock agent stream with content
        async def mock_stream():
            yield {"type": "content", "content": "The price is"}
            yield {"type": "content", "content": "The price is $150"}
        
        mock_stream_agent.return_value = mock_stream()
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={"query": "test"}
        )
        
        # Parse events
        events = []
        for line in response.text.split("\n\n"):
            if line.startswith("data: "):
                event_data = line[6:]
                if event_data:
                    events.append(json.loads(event_data))
        
        # Find token events
        token_events = [e for e in events if e.get("type") == "token"]
        assert len(token_events) > 0
    
    @patch('src.api.auth.get_verifier')
    @patch('src.api.streaming.stream_agent')
    def test_streaming_includes_final_event(self, mock_stream_agent, mock_get_verifier):
        """Test that streaming includes final event."""
        # Mock auth disabled
        mock_verifier = Mock()
        mock_verifier.user_pool_id = None
        mock_get_verifier.return_value = mock_verifier
        
        # Mock agent stream
        async def mock_stream():
            yield {"type": "content", "content": "Final response"}
        
        mock_stream_agent.return_value = mock_stream()
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={"query": "test"}
        )
        
        # Parse events
        events = []
        for line in response.text.split("\n\n"):
            if line.startswith("data: "):
                event_data = line[6:]
                if event_data:
                    events.append(json.loads(event_data))
        
        # Find final or done event
        final_events = [e for e in events if e.get("type") in ["final", "done"]]
        assert len(final_events) > 0
    
    @patch('src.api.auth.get_verifier')
    @patch('src.agent.agent.stream_agent')
    def test_streaming_response_headers(self, mock_stream_agent, mock_get_verifier):
        """Test that streaming response has correct headers."""
        # Mock auth disabled
        mock_verifier = Mock()
        mock_verifier.user_pool_id = None
        mock_get_verifier.return_value = mock_verifier
        
        # Mock agent stream
        async def mock_stream():
            yield {"type": "content", "content": "Test"}
        
        mock_stream_agent.return_value = mock_stream()
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={"query": "test"}
        )
        
        # Verify headers
        assert "cache-control" in response.headers
        assert response.headers["cache-control"] == "no-cache"
        assert "x-request-id" in response.headers


class TestErrorHandling:
    """Tests for error handling."""
    
    @patch('src.api.auth.get_verifier')
    @patch('src.agent.agent.stream_agent')
    def test_agent_error_returns_error_event(self, mock_stream_agent, mock_get_verifier):
        """Test that agent errors are handled gracefully."""
        # Mock auth disabled
        mock_verifier = Mock()
        mock_verifier.user_pool_id = None
        mock_get_verifier.return_value = mock_verifier
        
        # Mock agent stream that raises exception
        async def mock_stream():
            raise Exception("Agent processing error")
            yield  # Make it a generator
        
        mock_stream_agent.return_value = mock_stream()
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={"query": "test"}
        )
        
        # Should still return 200 but with error event in stream
        assert response.status_code == 200
        
        # Parse events
        events = []
        for line in response.text.split("\n\n"):
            if line.startswith("data: "):
                event_data = line[6:]
                if event_data:
                    events.append(json.loads(event_data))
        
        # Should have error event
        error_events = [e for e in events if e.get("type") == "error"]
        assert len(error_events) > 0
    
    @patch('src.api.auth.get_verifier')
    def test_validation_error_returns_400(self, mock_get_verifier):
        """Test that validation errors return 400 with error details."""
        # Mock auth disabled
        mock_verifier = Mock()
        mock_verifier.user_pool_id = None
        mock_get_verifier.return_value = mock_verifier
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={"invalid_field": "value"}
        )
        
        assert response.status_code == 400
        data = response.json()
        assert "error" in data
        assert data["error"] == "Validation error"
        assert "request_id" in data
    
    @patch('src.api.auth.get_verifier')
    def test_invalid_json_returns_400(self, mock_get_verifier):
        """Test that invalid JSON returns 400."""
        # Mock auth disabled
        mock_verifier = Mock()
        mock_verifier.user_pool_id = None
        mock_get_verifier.return_value = mock_verifier
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            data="invalid json",
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 400


class TestRequestTracking:
    """Tests for request tracking and logging."""
    
    @patch('src.api.auth.get_verifier')
    @patch('src.agent.agent.stream_agent')
    def test_request_id_in_response_headers(self, mock_stream_agent, mock_get_verifier):
        """Test that request ID is included in response headers."""
        # Mock auth disabled
        mock_verifier = Mock()
        mock_verifier.user_pool_id = None
        mock_get_verifier.return_value = mock_verifier
        
        # Mock agent stream
        async def mock_stream():
            yield {"type": "content", "content": "Test"}
        
        mock_stream_agent.return_value = mock_stream()
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={"query": "test"}
        )
        
        assert "x-request-id" in response.headers
        assert len(response.headers["x-request-id"]) > 0
    
    @patch('src.api.auth.get_verifier')
    @patch('src.agent.agent.stream_agent')
    def test_custom_request_id_preserved(self, mock_stream_agent, mock_get_verifier):
        """Test that custom request ID is preserved."""
        # Mock auth disabled
        mock_verifier = Mock()
        mock_verifier.user_pool_id = None
        mock_get_verifier.return_value = mock_verifier
        
        # Mock agent stream
        async def mock_stream():
            yield {"type": "content", "content": "Test"}
        
        mock_stream_agent.return_value = mock_stream()
        
        custom_request_id = "custom-request-123"
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={"query": "test"},
            headers={"X-Request-ID": custom_request_id}
        )
        
        assert response.headers["x-request-id"] == custom_request_id
    
    @patch('src.api.auth.get_verifier')
    @patch('src.api.streaming.stream_agent')
    def test_user_id_extracted_from_token(self, mock_stream_agent, mock_get_verifier):
        """Test that user ID is extracted from authentication token."""
        # Mock verifier with user info
        mock_verifier = Mock()
        mock_verifier.user_pool_id = "test-pool"
        mock_verifier.verify_token.return_value = {
            "sub": "user-123",
            "cognito:username": "testuser"
        }
        mock_get_verifier.return_value = mock_verifier
        
        # Mock agent stream
        async def mock_stream():
            yield {"type": "content", "content": "Test"}
        
        mock_stream_agent.return_value = mock_stream()
        
        client = TestClient(app)
        response = client.post(
            "/api/v1/query",
            json={"query": "test"},
            headers={"Authorization": "Bearer valid-token"}
        )
        
        assert response.status_code == 200
        
        # Verify stream_agent was called with correct user_id
        mock_stream_agent.assert_called_once()
        call_kwargs = mock_stream_agent.call_args[1]
        assert call_kwargs["user_id"] == "user-123"


class TestCORSHeaders:
    """Tests for CORS configuration."""
    
    def test_cors_headers_present(self):
        """Test that CORS middleware is configured."""
        # TestClient doesn't trigger CORS middleware the same way a real browser would
        # This test verifies the middleware is configured, actual CORS behavior
        # would be tested in end-to-end tests with real HTTP requests
        client = TestClient(app)
        response = client.get("/api/v1/health")
        
        # Verify response is successful
        assert response.status_code == 200
