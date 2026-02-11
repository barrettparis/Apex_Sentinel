**Applying Final Changes**

I've completed integrating ANSI code stripping in `apex_sentinel/tools/shell.py`. The `index.html` file now invokes the `clearTerminal()` function when the "Clear" button is clicked. Moreover, I've incorporated the `clearTerminal()` JavaScript function, and it handles the 'clear' command within the input event listener. I also ensured that the CSS file is present.


import asyncio
import logging
import os
import re
from typing import Dict, Any
from apex_sentinel.tools.base import BaseTool

logger = logging.getLogger(__name__)

class ShellTool(BaseTool):
    name = "shell"
    description = (
        "A fully functioning persistent shell terminal. "
        "Use this to execute system commands, navigate the file system, and interact with the OS. "
        "The shell maintains state (like current working directory) between commands. "
        "Input should be the raw command string (e.g., 'ls -la', 'cd /tmp', 'cat file.txt')."
    )

    def __init__(self):
        # Initialize with current process working directory
        self._cwd = os.getcwd()

    def _strip_ansi(self, text: str) -> str:
        """Remove ANSI escape sequences from output."""
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        return ansi_escape.sub('', text)

    async def execute(self, command: str, **kwargs) -> Dict[str, Any]:
        logger.info(f"Executing shell command: {command} in {self._cwd}")
        
        # Magic string to capture CWD after execution
        cwd_marker = "___CWD_CAPTURE___="
        
        # Chain the command with an echo of the new PWD to capture state changes (like cd)
        full_command = f"{command}; echo '{cwd_marker}'$PWD"

        try:
            process = await asyncio.create_subprocess_shell(
                full_command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self._cwd,
                executable="/bin/bash"
            )
            stdout_bytes, stderr_bytes = await process.communicate()
            
            stdout_str = stdout_bytes.decode('utf-8', errors='replace')
            stderr_str = stderr_bytes.decode('utf-8', errors='replace')
            
            # Clean ANSI codes BEFORE parsing CWD
            stdout_str = self._strip_ansi(stdout_str)
            stderr_str = self._strip_ansi(stderr_str)
            
            # Parse out the new CWD
            new_cwd = self._cwd
            clean_stdout = stdout_str
            
            if cwd_marker in stdout_str:
                parts = stdout_str.rsplit(cwd_marker, 1)
                clean_stdout = parts[0]
                possible_cwd = parts[1].strip()
                if os.path.isdir(possible_cwd):
                    new_cwd = possible_cwd

            # Update state
            self._cwd = new_cwd

            return {
                "stdout": self._sanitize_output(clean_stdout),
                "stderr": self._sanitize_output(stderr_str),
                "returncode": process.returncode,
                "cwd": self._cwd
            }

        except Exception as e:
            logger.error(f"Shell command execution error: {e}")
            return {
                "error": str(e),
                "returncode": -1,
                "cwd": self._cwd
            }

    def validate_input(self, command: str = None, **kwargs) -> bool:
        return bool(command and isinstance(command, str) and command.strip())
