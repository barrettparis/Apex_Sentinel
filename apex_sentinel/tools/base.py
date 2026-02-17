import logging
from abc import ABC, abstractmethod
from typing import Dict, Any

logger = logging.getLogger(__name__)

class BaseTool(ABC):
    """
    Abstract base class for all tools.
    """
    
    tool_name: str = "base"
    
    @abstractmethod
    async def execute(self, **kwargs) -> Dict[str, Any]:
        """Execute the tool with given parameters"""
        pass
    
    def get_name(self) -> str:
        """Get tool name"""
        return self.tool_name
