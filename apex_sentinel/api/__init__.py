"""
API package.

This project primarily runs via FastAPI (`apex_sentinel.api.server:app`).
Flask support is optional and should be imported lazily so environments without
Flask can still run the FastAPI server.
"""

from typing import Any


def create_flask_app() -> Any:
    """Create the legacy Flask app (requires Flask dependencies)."""
    try:
        from apex_sentinel.api.app import create_app  # noqa: WPS433
        from apex_sentinel.core.config import settings  # noqa: WPS433
    except ModuleNotFoundError as e:
        raise RuntimeError(
            "Flask app requested but Flask dependencies are not installed. "
            "Run the FastAPI server via `uvicorn apex_sentinel.api.server:app`."
        ) from e

    return create_app(settings)
