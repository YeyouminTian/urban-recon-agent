"""Rate limiter for API calls."""

import asyncio
import time
from typing import Optional


class RateLimiter:
    """Async rate limiter to enforce QPS limits."""
    
    def __init__(self, qps: float):
        """
        Initialize rate limiter.
        
        Args:
            qps: Queries per second limit
        """
        self.min_interval = 1.0 / qps
        self.last_request_time: Optional[float] = None
        self.lock = asyncio.Lock()
    
    async def acquire(self) -> None:
        """
        Acquire permission to make a request.
        
        Waits if necessary to ensure minimum interval between requests.
        """
        async with self.lock:
            now = time.time()
            
            if self.last_request_time is not None:
                elapsed = now - self.last_request_time
                if elapsed < self.min_interval:
                    sleep_time = self.min_interval - elapsed
                    await asyncio.sleep(sleep_time)
                    now = time.time()
            
            self.last_request_time = now
