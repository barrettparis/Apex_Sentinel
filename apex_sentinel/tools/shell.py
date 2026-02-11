import asyncio
import logging
from typing import Dict, Any
from apex_sentinel.tools.base import BaseTool

logger = logging.getLogger(__name__)

class ShellTool(BaseTool):
    name = "shell"
    description = "Execute shell commands directly in the environment. Use with caution."

    async def execute(self, command: str, **kwargs) -> Dict[str, Any]:
        logger.info(f"Executing shell command: {command}")
        try:
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()
            
            return {
                "stdout": self._sanitize_output(stdout.decode('utf-8', errors='replace')),
                "stderr": self._sanitize_output(stderr.decode('utf-8', errors='replace')),
                "returncode": process.returncode
            }
        except Exception as e:
            logger.error(f"Shell command execution error: {e}")
            return {
                "error": str(e),
                "returncode": -1
            }

    def validate_input(self, command: str = None, **kwargs) -> bool:
        return bool(command and isinstance(command, str) and command.strip())
