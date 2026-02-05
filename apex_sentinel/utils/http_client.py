import aiohttp
from typing import Optional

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
