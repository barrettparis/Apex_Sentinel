import asyncio
import logging
from typing import Dict, Any, List
from apex_sentinel.tools.base import BaseTool
from apex_sentinel.tools.registry import registry

logger = logging.getLogger(__name__)

class HttpxTool(BaseTool):
    """
    HTTPX web server discovery tool.
    """
    
    tool_name = "httpx"
    
    async def execute(self, targets: List[str]) -> Dict[str, Any]:
        """
        Execute HTTPX to find live web servers.
        
        Args:
            targets: List of targets to scan
            
        Returns:
            Dictionary with command output
        """
        targets_str = " ".join(targets)
        command = f"httpx -silent -follow-redirects -timeout 5 {targets_str}"
        shell_tool = registry.get("shell")
        
        if not shell_tool:
            return {"error": "Shell tool not available"}
        
        try:
            result = await shell_tool.execute(command)
            return result
        except Exception as e:
            logger.error(f"HTTPX execution failed: {e}")
            return {"error": str(e)}


# Register the tool with the global registry
registry.register_tool(HttpxTool())
