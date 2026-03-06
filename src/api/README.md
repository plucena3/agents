# FastAPI Application

This module implements the FastAPI application for the AWS Stock Agent System.

## Components

### Core Application (`app.py`)
- FastAPI application with core endpoints
- `/api/v1/health` - Health check endpoint
- `/api/v1/query` - Query endpoint with streaming responses
- Middleware for authentication, request ID tracking, and CORS
- Global exception handlers

### Models (`models.py`)
- `QueryRequest` - Request model for query endpoint
- `HealthResponse` - Response model for health check
- `StreamEvent` - Model for streaming events (SSE)
- `ErrorResponse` - Model for error responses

### Authentication (`auth.py`)
- `CognitoJWTVerifier` - Verifies JWT tokens from AWS Cognito
- `auth_middleware` - Middleware for extracting and verifying tokens
- Caches Cognito public keys for efficient validation
- Returns 401 for invalid/expired tokens

### Streaming (`streaming.py`)
- `create_sse_stream` - Creates Server-Sent Events stream from agent
- `handle_streaming_response` - Wrapper with error handling and cleanup
- Filters events by type: token, tool_call, tool_result, final, error
- Handles client disconnection gracefully

### Logging (`logging_config.py`)
- `CloudWatchFormatter` - JSON formatter for CloudWatch compatibility
- `setup_logging` - Configures structured logging
- `LoggerAdapter` - Adds context fields (request_id, user_id, session_id)

### Error Handlers (`error_handlers.py`)
- `validation_exception_handler` - Handles validation errors (400)
- `http_exception_handler` - Handles HTTP exceptions (401, 403, 404, etc.)
- `global_exception_handler` - Handles all unhandled exceptions (500)

## Environment Variables

Required:
- `OPENAI_API_KEY` - OpenAI API key for LLM
- `LANGFUSE_PUBLIC_KEY` - Langfuse public key for observability
- `LANGFUSE_SECRET_KEY` - Langfuse secret key

Optional:
- `COGNITO_USER_POOL_ID` - AWS Cognito User Pool ID (if not set, auth is disabled)
- `COGNITO_CLIENT_ID` - AWS Cognito Client ID
- `AWS_REGION` - AWS region (default: us-east-1)
- `LOG_LEVEL` - Logging level (default: INFO)

## Running the Application

### Development
```bash
# Set environment variables
export OPENAI_API_KEY=your_key
export LANGFUSE_PUBLIC_KEY=your_key
export LANGFUSE_SECRET_KEY=your_key

# Run with uvicorn
uvicorn src.api.app:app --reload --host 0.0.0.0 --port 8000
```

### Production
```bash
# Run with multiple workers
uvicorn src.api.app:app --host 0.0.0.0 --port 8000 --workers 4
```

## API Usage

### Health Check
```bash
curl http://localhost:8000/api/v1/health
```

Response:
```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:00.000Z",
  "version": "1.0.0"
}
```

### Query with Streaming
```bash
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -d '{"query": "What is the stock price for Amazon right now?"}' \
  --no-buffer
```

Response (Server-Sent Events):
```
data: {"type":"tool_call","content":"Calling tool: get_realtime_stock_price","data":{"tool":"get_realtime_stock_price","args":{"ticker":"AMZN"}},"timestamp":"2024-01-15T10:30:01.000Z"}

data: {"type":"tool_result","content":"Tool result received","data":{"tool":"get_realtime_stock_price","result":{...}},"timestamp":"2024-01-15T10:30:02.000Z"}

data: {"type":"token","content":"The current stock price for Amazon (AMZN) is $150.25...","timestamp":"2024-01-15T10:30:03.000Z"}

data: {"type":"final","content":"The current stock price for Amazon (AMZN) is $150.25...","data":{"request_id":"..."},"timestamp":"2024-01-15T10:30:04.000Z"}

data: {"type":"done","content":"Stream complete","data":{"request_id":"..."},"timestamp":"2024-01-15T10:30:04.000Z"}
```

## Authentication

When `COGNITO_USER_POOL_ID` is set, all requests (except `/api/v1/health`) require a valid JWT token in the Authorization header:

```
Authorization: Bearer <JWT_TOKEN>
```

The token is verified against the Cognito User Pool, and the user ID is extracted from the `sub` claim.

If `COGNITO_USER_POOL_ID` is not set, authentication is disabled for development purposes.

## Error Handling

### Validation Error (400)
```json
{
  "error": "Validation error",
  "detail": "Invalid request: 1 validation error(s)",
  "request_id": "..."
}
```

### Authentication Error (401)
```json
{
  "error": "HTTP 401",
  "detail": "Invalid or expired token",
  "request_id": "..."
}
```

### Internal Server Error (500)
```json
{
  "error": "Internal server error",
  "detail": "An unexpected error occurred. Please try again later.",
  "request_id": "..."
}
```

## Logging

All logs are output in JSON format for CloudWatch compatibility:

```json
{
  "timestamp": "2024-01-15T10:30:00.000Z",
  "level": "INFO",
  "logger": "src.api.app",
  "message": "Query request - request_id: ..., user_id: ..., session_id: ..., query: ...",
  "request_id": "...",
  "user_id": "...",
  "session_id": "...",
  "source": {
    "file": "/path/to/file.py",
    "line": 123,
    "function": "query_agent"
  }
}
```

## Testing

Run the structure test:
```bash
python test_api_structure.py
```

This verifies that all API components are correctly implemented without requiring agent dependencies.
