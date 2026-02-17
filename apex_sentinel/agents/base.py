import logging
from abc import ABC, abstractmethod
from typing import Dict, Any

logger = logging.getLogger(__name__)

class BaseAgent(ABC):
    """
    Abstract base class for all agents.
    """
    
    def __init__(self, target: str):
        self.target = target
        self.logger = logging.getLogger(self.__class__.__name__)
    
    @abstractmethod
    async def execute(self) -> Dict[str, Any]:
        """Execute the agent's mission and return results"""
        pass
    
    def is_ready(self) -> bool:
        """Check if agent is ready to execute"""
        return True
    
    def get_name(self) -> str:
        """Get agent name"""
        return self.__class__.__name__
