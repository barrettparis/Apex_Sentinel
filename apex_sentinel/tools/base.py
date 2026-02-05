from abc import ABC, abstractmethod
from pydantic import BaseModel

class BaseTool(ABC):
    name: str
    description: str
    
    @abstractmethod
    async def execute(self, **kwargs) -> dict:
        """Execute the tool and return results"""
        pass
    
    @abstractmethod
    def validate_input(self, **kwargs) -> bool:
        """Validate inputs before execution"""
        pass
