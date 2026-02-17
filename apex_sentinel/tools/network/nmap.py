import asyncio
import logging
from typing import Dict, Any
from apex_sentinel.tools.base import BaseTool
from apex_sentinel.tools.shell import ShellTool

logger = logging.getLogger(__name__)

class NmapTool(BaseTool):
    """
    Nmap network scanning tool.
    """
    
    tool_name = "nmap"
    
    async def execute(self, target: str, options: str = "-T4 -F") -> Dict[str, Any]:
        """
        Execute Nmap scan.
        
        Args:
            target: Target IP or hostname
            options: Nmap options
            
        Returns:
            Dictionary with command output
        """
        command = f"nmap {options} {target}"
        
        try:
            # Get shell tool instance from registry
            from apex_sentinel.tools.registry import registry
            shell_tool = registry.get("shell")
            
            if not shell_tool:
                return {"error": "Shell tool not available"}
            
            result = await shell_tool.execute(command)
            return result
        except Exception as e:
            logger.error(f"Nmap execution failed: {e}")
            return {"error": str(e)}
