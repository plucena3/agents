"""Pytest configuration and fixtures."""

import sys
from unittest.mock import MagicMock
import pytest

# Mock chromadb to avoid Python 3.14 compatibility issues with pydantic v1
# ChromaDB uses pydantic v1 which has compatibility issues with Python 3.14
mock_chromadb = MagicMock()
mock_chromadb.config = MagicMock()
mock_chromadb.config.Settings = MagicMock
sys.modules['chromadb'] = mock_chromadb
sys.modules['chromadb.config'] = mock_chromadb.config

# Mock langfuse to avoid Python 3.14 compatibility issues with pydantic v1
# Langfuse also uses pydantic v1 which has compatibility issues with Python 3.14
mock_langfuse = MagicMock()
mock_langfuse.callback = MagicMock()
mock_langfuse.callback.CallbackHandler = MagicMock
sys.modules['langfuse'] = mock_langfuse
sys.modules['langfuse.callback'] = mock_langfuse.callback
