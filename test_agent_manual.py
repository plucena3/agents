"""Manual test script for the agent."""

import asyncio
import os
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Set up logging
logging.basicConfig(level=logging.INFO)

from src.agent import run_agent, stream_agent


async def test_basic_agent():
    """Test basic agent functionality."""
    print("\n=== Testing Basic Agent ===")
    
    query = "What is the current stock price for Amazon?"
    print(f"Query: {query}\n")
    
    try:
        result = await run_agent(
            query=query,
            session_id="test-session",
            user_id="test-user"
        )
        print(f"Response: {result['response']}")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


async def test_streaming_agent():
    """Test streaming agent functionality."""
    print("\n=== Testing Streaming Agent ===")
    
    query = "What is the current stock price for Amazon?"
    print(f"Query: {query}\n")
    
    try:
        async for event in stream_agent(
            query=query,
            session_id="test-session-stream",
            user_id="test-user"
        ):
            print(f"Event: {event}")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


async def main():
    """Run all tests."""
    # Check for required environment variables
    if not os.getenv("OPENAI_API_KEY"):
        print("ERROR: OPENAI_API_KEY not set")
        return
    
    print("Environment check passed")
    
    # Run tests
    await test_basic_agent()
    # await test_streaming_agent()


if __name__ == "__main__":
    asyncio.run(main())
