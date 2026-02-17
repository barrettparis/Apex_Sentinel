import asyncio
import logging
from typing import Dict, Any
from apex_sentinel.tools.base import BaseTool
from apex_sentinel.tools.registry import registry

logger = logging.getLogger(__name__)

class NucleiTool(BaseTool):
    """
    Nuclei vulnerability scanner.
    """
    
    tool_name = "nuclei"
    
    async def execute(self, target: str) -> Dict[str, Any]:
        """
        Execute Nuclei vulnerability scan.
        
        Args:
            target: Target URL or IP
            
        Returns:
            Dictionary with command output
        """
        command = f"nuclei -silent -target {target}"
        shell_tool = registry.get("shell")
        
        if not shell_tool:
            return {"error": "Shell tool not available"}
        
        try:
            result = await shell_tool.execute(command)
            return result
        except Exception as e:
            logger.error(f"Nuclei execution failed: {e}")
            return {"error": str(e)}
