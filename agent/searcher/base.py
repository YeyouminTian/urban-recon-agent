"""Base searcher abstract class."""

from abc import ABC, abstractmethod
from typing import Dict


class BaseSearcher(ABC):
    """Abstract base class for search implementations."""
    
    @abstractmethod
    async def search(self, query: str) -> Dict:
        """
        Execute a search query.
        
        Args:
            query: Search query string
        
        Returns:
            Dictionary with standardized search result format:
            {
                "ai_summary": str,
                "references": list[dict],
                "usage": dict
            }
        
        Raises:
            Exception: On search failure
        """
        pass
