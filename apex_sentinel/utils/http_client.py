import aiohttp
from typing import Optional, Any

class HTTPClient:
    _session: Optional[aiohttp.ClientSession] = None

    @classmethod
    async def get_session(cls) -> aiohttp.ClientSession:
        if cls._session is None or cls._session.closed:
            # Optimize connection pool limits
            connector = aiohttp.TCPConnector(limit=100, limit_per_host=20)
            cls._session = aiohttp.ClientSession(connector=connector)
        return cls._session

    @classmethod
    async def close(cls):
        if cls._session:
            await cls._session.close()
            cls._session = None

    @classmethod
    async def fetch(cls, url: str, method: str = "GET", **kwargs) -> Any:
        """Helper to perform a request and return parsed data (JSON or text)."""
        session = await cls.get_session()
        async with session.request(method, url, **kwargs) as response:
            response.raise_for_status()
            if "application/json" in response.headers.get("Content-Type", ""):
                return await response.json()
            return await response.text()
