import asyncio
import logging
import subprocess
import shlex
from typing import Dict, Any, List
from apex_sentinel.tools.base import BaseTool

logger = logging.getLogger(__name__)

class ShellTool(BaseTool):
    """Executes shell commands and returns results."""

    tool_name = "shell"

    def __init__(self, **kwargs):
        """Initialize ShellTool with optional config_model parameter."""
        super().__init__(**kwargs)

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


class GenericShellTool(BaseTool):
    """
    A generic tool for executing a command-line executable identified by its path.
    This class is used for dynamically discovered tools.
    """
    def __init__(self, tool_name: str, executable_path: str, **kwargs):
        self._tool_name = tool_name
        self._executable_path = executable_path
        self.shell_executor = ShellTool() # Use the existing ShellTool for execution
        super().__init__(**kwargs)

    @property
    def tool_name(self) -> str:
        return self._tool_name

    async def execute(self, **kwargs) -> Dict[str, Any]:
        """
        Executes the generic shell tool with provided arguments.
        All arguments are passed as strings to the command line.
        """
        command_parts = [self._executable_path]

        # Process kwargs to build the command string
        if kwargs:
            for key, value in kwargs.items():
                # Special handling for 'command' key if it's meant to be the full command
                if key == "command": # and self._tool_name == "shell": # Or if the tool is invoked as a direct shell command
                    command_parts = [str(value)] # Overwrite with the full command
                    break # Stop processing other kwargs as the command is complete
                # Simple argument mapping (can be enhanced for specific tools)
                elif key == "target":
                    command_parts.append(str(value))
                elif key == "domain":
                    command_parts.extend(["-d", str(value)])
                elif key == "options":
                    command_parts.extend(shlex.split(str(value)))
                else:
                    # Generic handling for other kwargs as --key value
                    if value is True: # For boolean flags
                        command_parts.append(f"--{key.replace('_', '-')}")
                    elif value is not False and value is not None:
                        command_parts.append(f"--{key.replace('_', '-')}")
                        command_parts.append(shlex.quote(str(value))) # Quote values to handle spaces

        full_command = " ".join(command_parts)
        logger.info(f"Executing generic tool '{self.tool_name}': {full_command}")
        
        # Pass timeout from kwargs if present
        timeout = kwargs.get("timeout", None)
        return await self.shell_executor.execute(command=full_command, timeout=timeout)
