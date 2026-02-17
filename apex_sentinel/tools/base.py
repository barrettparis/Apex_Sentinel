import asyncio
from typing import Dict, Any

class BaseTool:
    name: str = "base"
    
    async def execute(self, **kwargs) -> Dict[str, Any]:
        """Execute the tool"""
        raise NotImplementedError
    
    def check_available(self) -> bool:
        """Check if tool is available"""
        raise NotImplementedError
