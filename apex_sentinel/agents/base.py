import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

class BaseAgent:
    def __init__(self, target: str):
        self.target = target
        self.findings = []

    async def execute(self) -> Dict[str, Any]:
        raise NotImplementedError("Agent must implement execute method")
