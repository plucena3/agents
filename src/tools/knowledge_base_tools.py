"""Knowledge base search tools for agent."""

import os
import logging
from typing import Dict, Any, List
from openai import OpenAI

from ..knowledge_base.vector_store import VectorStore

logger = logging.getLogger(__name__)


class KnowledgeBaseTools:
    """Tools for searching the knowledge base."""
    
    def __init__(
        self,
        openai_api_key: str,
        vector_store_path: str = "./data/chroma",
        embedding_model: str = "text-embedding-3-small"
    ):
        """
        Initialize knowledge base tools.
        
        Args:
            openai_api_key: OpenAI API key for embeddings
            vector_store_path: Path to ChromaDB vector store
            embedding_model: OpenAI embedding model to use
        """
        self.client = OpenAI(api_key=openai_api_key)
        self.embedding_model = embedding_model
        self.vector_store = VectorStore(persist_directory=vector_store_path)
        logger.info("Initialized knowledge base tools")
    
    def _generate_query_embedding(self, query: str) -> List[float]:
        """
        Generate embedding for search query.
        
        Args:
            query: Search query text
            
        Returns:
            Embedding vector
        """
        response = self.client.embeddings.create(
            input=query,
            model=self.embedding_model
        )
        return response.data[0].embedding
    
    def search_knowledge_base(self, query: str, top_k: int = 3) -> Dict[str, Any]:
        """
        Search the knowledge base for relevant information.
        
        This tool searches through Amazon financial documents including annual reports
        and earnings releases to find information relevant to the query.
        
        Args:
            query: The search query describing what information to find
            top_k: Number of relevant chunks to return (default: 3)
            
        Returns:
            Dictionary containing:
                - results: List of relevant document chunks with metadata
                - query: The original search query
                
        Example:
            >>> search_knowledge_base("What is Amazon's AI business strategy?")
            {
                "results": [
                    {
                        "content": "Amazon's AI initiatives include...",
                        "source": "amazon_2024_annual_report",
                        "page": 15,
                        "relevance_score": 0.89
                    }
                ],
                "query": "What is Amazon's AI business strategy?"
            }
        """
        try:
            logger.info(f"Searching knowledge base for: {query}")
            
            # Generate query embedding
            query_embedding = self._generate_query_embedding(query)
            
            # Search vector store
            results = self.vector_store.search(
                query_embedding=query_embedding,
                top_k=top_k
            )
            
            logger.info(f"Found {len(results)} results")
            
            return {
                "results": results,
                "query": query
            }
            
        except Exception as e:
            logger.error(f"Error searching knowledge base: {e}")
            return {
                "results": [],
                "query": query,
                "error": str(e)
            }


# Singleton instance for tool usage
_kb_tools_instance = None


def get_knowledge_base_tools() -> KnowledgeBaseTools:
    """Get or create singleton instance of knowledge base tools."""
    global _kb_tools_instance
    
    if _kb_tools_instance is None:
        openai_api_key = os.getenv("OPENAI_API_KEY")
        if not openai_api_key:
            raise ValueError("OPENAI_API_KEY environment variable not set")
        
        _kb_tools_instance = KnowledgeBaseTools(openai_api_key=openai_api_key)
    
    return _kb_tools_instance


def search_knowledge_base(query: str, top_k: int = 3) -> Dict[str, Any]:
    """
    Search the knowledge base for relevant information.
    
    This is the main tool function that agents will call.
    
    Args:
        query: The search query describing what information to find
        top_k: Number of relevant chunks to return (default: 3)
        
    Returns:
        Dictionary containing search results with source attribution
    """
    kb_tools = get_knowledge_base_tools()
    return kb_tools.search_knowledge_base(query, top_k)
