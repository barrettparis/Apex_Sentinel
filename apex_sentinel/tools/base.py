from abc import ABC, abstractmethod
from pydantic import BaseModel
import re
from apex_sentinel.utils.rate_limit import global_rate_limiter

class BaseTool(ABC):
    name: str
    description: str
    
    async def run(self, **kwargs) -> dict:
        """Rate-limited execution wrapper"""
        if not self.validate_input(**kwargs):
            raise ValueError(f"Invalid input for tool {self.name}")

        await global_rate_limiter.acquire()
        return await self.execute(**kwargs)

    @abstractmethod
    async def execute(self, **kwargs) -> dict:
        """Execute the tool and return results"""
        pass
    
    @abstractmethod
    def validate_input(self, **kwargs) -> bool:
        """Validate inputs before execution"""
        pass

    def get_input_schema(self) -> dict:
        """Return JSON schema describing expected input parameters for execute method"""
        raise NotImplementedError("Subclasses must implement get_input_schema")

    def _sanitize_output(self, output: str) -> str:
        """Remove ANSI escape codes and other control characters"""
        if not output:
            return ""
        # Regex to remove ANSI escape sequences
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        cleaned = ansi_escape.sub('', output)
        # Remove null bytes which can cause issues in downstream processing
        return cleaned.replace('\x00', '')
