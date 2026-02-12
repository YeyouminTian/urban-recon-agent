"""Baidu Qianfan AI Search implementation."""

import asyncio
import json
from typing import Any, Dict, List

import aiohttp
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

from agent.searcher.base import BaseSearcher


class BaiduQianfanSearcher(BaseSearcher):
    """Baidu Qianfan Web Search API implementation."""
    
    def __init__(
        self,
        api_key: str,
        api_url: str,
        recency_filter: str = "year",
        top_k: int = 10,
        timeout: int = 300,
    ):
        """
        Initialize Baidu Qianfan searcher.
        
        Args:
            api_key: API key for authentication
            api_url: API endpoint URL (should be web_search endpoint)
            recency_filter: Recency filter (week, month, semiyear, year)
            top_k: Number of web results to return (max 50)
            timeout: Request timeout in seconds
        """
        self.api_key = api_key
        self.api_url = api_url
        self.recency_filter = recency_filter
        self.top_k = min(top_k, 50)  # Max 50 for web type
        self.timeout = aiohttp.ClientTimeout(total=timeout)
    
    def _build_request(self, query: str) -> Dict[str, Any]:
        """
        Build request body for web search API.
        
        Args:
            query: Search query string (max 72 characters, will be truncated)
        
        Returns:
            Request body dictionary
        """
        # Truncate query to 72 characters (36 Chinese characters)
        # One Chinese character = 2 characters
        if len(query.encode('utf-8')) > 72:
            # Truncate by bytes
            query_bytes = query.encode('utf-8')[:72]
            query = query_bytes.decode('utf-8', errors='ignore')
        
        request_body = {
            "messages": [
                {
                    "content": query,
                    "role": "user"
                }
            ],
            "search_source": "baidu_search_v2",
            "resource_type_filter": [
                {"type": "web", "top_k": self.top_k}
            ]
        }
        
        # Add recency filter if specified
        if self.recency_filter:
            # Map old values to new API values
            recency_map = {
                "day": "week",  # New API doesn't support day, use week as fallback
                "week": "week",
                "month": "month",
                "semiyear": "semiyear",
                "year": "year",
                "none": None
            }
            mapped_filter = recency_map.get(self.recency_filter.lower(), self.recency_filter)
            if mapped_filter:
                request_body["search_recency_filter"] = mapped_filter
        
        return request_body
    
    def _parse_response(self, response_json: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse web search API response.
        
        Args:
            response_json: Raw API response
        
        Returns:
            Standardized result dictionary
        """
        result = {
            "ai_summary": "",  # New API doesn't provide AI summary
            "references": [],
            "usage": {}  # New API doesn't provide usage info
        }
        
        # Extract references (web type only)
        # New API only returns references, no choices/ai_summary
        for ref in response_json.get("references", []):
            if ref.get("type") == "web":
                result["references"].append({
                    "title": ref.get("title", ""),
                    "content": ref.get("content", ""),
                    "url": ref.get("url", ""),
                    "date": ref.get("date", ""),
                    "source": ref.get("web_anchor", "")
                })
        
        return result
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=4),
        retry=retry_if_exception_type((aiohttp.ClientError, asyncio.TimeoutError)),
        reraise=True,
    )
    async def search(self, query: str) -> Dict[str, Any]:
        """
        Execute search query.
        
        Args:
            query: Search query string
        
        Returns:
            Standardized search result dictionary
        
        Raises:
            aiohttp.ClientError: On HTTP errors
            asyncio.TimeoutError: On timeout
        """
        headers = {
            "X-Appbuilder-Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = self._build_request(query)
        
        async with aiohttp.ClientSession(timeout=self.timeout) as session:
            async with session.post(self.api_url, headers=headers, json=payload) as response:
                # Handle rate limiting (429)
                if response.status == 429:
                    retry_after = int(response.headers.get("Retry-After", 5))
                    await asyncio.sleep(retry_after)
                    # Retry once more after waiting
                    async with session.post(self.api_url, headers=headers, json=payload) as retry_response:
                        retry_response.raise_for_status()
                        response_json = await retry_response.json()
                        return self._parse_response(response_json)
                
                response.raise_for_status()
                response_json = await response.json()
                return self._parse_response(response_json)
