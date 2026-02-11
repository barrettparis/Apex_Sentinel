import time
import logging
import functools
from typing import Callable, Any

logger = logging.getLogger(__name__)

def profile_async(func: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(func)
    async def wrapper(*args, **kwargs) -> Any:
        start_time = time.perf_counter()
        try:
            return await func(*args, **kwargs)
        finally:
            end_time = time.perf_counter()
            duration = end_time - start_time
            logger.info(f"PERFORMANCE: {func.__name__} took {duration:.4f} seconds")
    return wrapper

def profile_sync(func: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(func)
    def wrapper(*args, **kwargs) -> Any:
        start_time = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            end_time = time.perf_counter()
            duration = end_time - start_time
            logger.info(f"PERFORMANCE: {func.__name__} took {duration:.4f} seconds")
    return wrapper
