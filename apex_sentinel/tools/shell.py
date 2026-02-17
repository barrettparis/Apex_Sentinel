import asyncio
import logging
import subprocess
from typing import Dict, Any
from apex_sentinel.tools.base import BaseTool

logger = logging.getLogger(__name__)

class ShellTool(BaseTool):
    """Executes shell commands and returns results."""

    tool_name = "shell"

    async def execute(self, command: str, **kwargs) -> Dict[str, Any]:
        """Execute a shell command.

        Args:
            command: Command to execute
            timeout: Optional timeout in seconds

        Returns:
            Dictionary with stdout, stderr, and exit_code
        """
        result = {
            "stdout": "",
            "stderr": "",
            "exit_code": 0,
            "command": command
        }

        timeout = kwargs.get("timeout", None)

        try:
            # Use asyncio.create_subprocess_shell for async execution
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            if timeout:
                try:
                    stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
                except asyncio.TimeoutError:
                    process.kill()
                    stdout, stderr = await process.communicate()
                    result["error"] = "Command timed out"
            else:
                stdout, stderr = await process.communicate()

            result["stdout"] = stdout.decode('utf-8') if stdout else ""
            result["stderr"] = stderr.decode('utf-8') if stderr else ""
            result["exit_code"] = process.returncode

            logger.info(f"Executed: {command} (Exit: {process.returncode})")

        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Command execution failed: {e}")

        return result
