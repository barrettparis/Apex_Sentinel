import asyncio
import logging
from typing import Dict, Any
from apex_sentinel.tools.base import BaseTool
from apex_sentinel.tools.registry import registry

logger = logging.getLogger(__name__)

class SubfinderTool(BaseTool):
    """
    Subfinder subdomain discovery tool.
    """
    
    tool_name = "subfinder"
    
    async def execute(self, domain: str) -> Dict[str, Any]:
        """
        Execute Subfinder for subdomain discovery.
        
        Args:
            domain: Target domain
            
        Returns:
            Dictionary with command output
        """
        command = f"subfinder -d {domain} -silent"
        shell_tool = registry.get("shell")
        
        if not shell_tool:
            return {"error": "Shell tool not available"}
        
        try:
            result = await shell_tool.execute(command)
            return result
        except Exception as e:
            logger.error(f"Subfinder execution failed: {e}")
            return {"error": str(e)}


# Register the tool with the global registry
registry.register_tool(SubfinderTool())
