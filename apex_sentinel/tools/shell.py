import asyncio
import subprocess
from typing import Dict, Any
from apex_sentinel.tools.base import BaseTool

class ShellTool(BaseTool):
    name = "shell"
    
    async def execute(self, command: str) -> Dict[str, Any]:
        """Execute shell command"""
        try:
            # Run command
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            return {
                "success": process.returncode == 0,
                "stdout": stdout.decode(),
                "stderr": stderr.decode(),
                "command": command
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "command": command
            }

    def check_available(self) -> bool:
        """Check if shell is available"""
        return True
