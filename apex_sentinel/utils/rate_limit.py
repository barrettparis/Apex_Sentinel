import asyncio
import time
from apex_sentinel.core.config import settings

class RateLimiter:
    def __init__(self):
        self._tokens = float(settings.max_requests_per_minute)
        self._updated_at = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self):
        async with self._lock:
            now = time.monotonic()
            time_passed = now - self._updated_at
            self._updated_at = now
            
            # Replenish tokens
            replenish_rate = settings.max_requests_per_minute / 60.0
            new_tokens = time_passed * replenish_rate
            self._tokens = min(float(settings.max_requests_per_minute), self._tokens + new_tokens)
            
            if self._tokens < 1:
                wait_time = (1 - self._tokens) / replenish_rate
                await asyncio.sleep(wait_time)
                self._tokens = 0
            else:
                self._tokens -= 1

    async def __aenter__(self):
        await self.acquire()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass

global_rate_limiter = RateLimiter()
