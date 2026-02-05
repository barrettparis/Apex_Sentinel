from abc import ABC, abstractmethod
from pydantic import BaseModel
import re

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

    def _sanitize_output(self, output: str) -> str:
        """Remove ANSI escape codes and other control characters"""
        if not output:
            return ""
        # Regex to remove ANSI escape sequences
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        return ansi_escape.sub('', output)
