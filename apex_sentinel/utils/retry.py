import asyncio
import logging
import functools
import time
import inspect
from typing import Type, Tuple, Callable, Any

logger = logging.getLogger(__name__)

def retry_with_backoff(
    retries: int = 3,
    backoff_in_seconds: float = 1.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,)
):
    """
    Retry decorator with exponential backoff.
    Supports both synchronous and asynchronous functions.
    """
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(func):
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs) -> Any:
                x = 0
                while True:
                    try:
                        return await func(*args, **kwargs)
                    except exceptions as e:
                        if x == retries:
                            logger.error(f"Function {func.__name__} failed after {retries} retries: {e}")
                            raise
                        else:
                            wait = (backoff_in_seconds * 2 ** x)
                            logger.warning(f"Function {func.__name__} failed: {e}. Retrying in {wait}s...")
                            await asyncio.sleep(wait)
                            x += 1
            return async_wrapper
        else:
            @functools.wraps(func)
            def sync_wrapper(*args, **kwargs) -> Any:
                x = 0
                while True:
                    try:
                        return func(*args, **kwargs)
                    except exceptions as e:
                        if x == retries:
                            logger.error(f"Function {func.__name__} failed after {retries} retries: {e}")
                            raise
                        else:
                            wait = (backoff_in_seconds * 2 ** x)
                            logger.warning(f"Function {func.__name__} failed: {e}. Retrying in {wait}s...")
                            time.sleep(wait)
                            x += 1
            return sync_wrapper
    return decorator
