import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, Type
from pydantic import BaseModel

logger = logging.getLogger(__name__)

class BaseTool(ABC):
    """
    Abstract base class for all tools.
    """
    
    tool_name: str = "base"
    category: str = "Misc"
    
    @property
    def config_model(self) -> Type[BaseModel]:
        """Returns the Pydantic model defining the tool's arguments."""
        # Return a concrete subclass instead of BaseModel itself
        return type(self.__class__.__name__ + "Config", (BaseModel,), {})

    @abstractmethod
    async def execute(self, **kwargs) -> Dict[str, Any]:
        """Execute the tool with given parameters"""
        pass
    
    def get_name(self) -> str:
        """Get tool name"""
        return self.tool_name
