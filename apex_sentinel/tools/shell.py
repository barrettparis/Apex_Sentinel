import asyncio
import logging
import os
from typing import Dict, Any
from pathlib import Path
from apex_sentinel.tools.base import BaseTool
from apex_sentinel.core.config import settings

logger = logging.getLogger(__name__)

class ShellTool(BaseTool):
    name = "shell"
    description = (
        "A fully functioning persistent shell terminal. "
        "Use this to execute system commands, navigate the file system, and interact with the OS. "
        "The shell maintains state (like current working directory) between commands. "
        "Input should be the raw command string (e.g., 'ls -la', 'cd /tmp', 'cat file.txt')."
    )
    
    # Safety limits
    TIMEOUT_SECONDS = 60
    MAX_OUTPUT_LENGTH = 8000

    def __init__(self):
        # Initialize with current process working directory
        self._cwd = os.getcwd()

    def get_input_schema(self) -> Dict[str, Any]:
        """Return JSON schema for Shell tool inputs."""
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "Shell command to execute",
                    "pattern": "^[^\\n\\r]+$",
                    "minLength": 1
                },
                "timeout": {
                    "type": "integer",
                    "description": "Timeout in seconds for command execution",
                    "minimum": 1,
                    "maximum": 300,
                    "default": 60
                }
            },
            "required": ["command"],
            "additionalProperties": False
        }

    def _get_env(self) -> Dict[str, str]:
        """Construct environment with enhanced PATH."""
        env = os.environ.copy()
        tools_dir = str(settings.tools_dir)
        home = str(Path.home())
        
        # Standard additional paths
        additional_paths = [
            tools_dir,
            os.path.join(tools_dir, "bin"),
            os.path.join(home, "go", "bin"),
            os.path.join(home, ".local", "bin"),
            "/usr/local/go/bin"
        ]
        
        # Add immediate subdirectories of tools_dir to PATH (e.g. tools/subfinder/)
        # This helps if the binary is inside a repo folder
        try:
            if os.path.exists(tools_dir):
                for item in os.listdir(tools_dir):
                    full_path = os.path.join(tools_dir, item)
                    if os.path.isdir(full_path):
                        additional_paths.append(full_path)
        except Exception:
            pass
            
        # Prepend to existing PATH
        current_path = env.get("PATH", "")
        env["PATH"] = os.pathsep.join(additional_paths + [current_path])
        return env

    async def execute(self, command: str, timeout: int = None, **kwargs) -> Dict[str, Any]:
        log_cmd = command
        if kwargs.get('log_mask'):
            log_cmd = command.replace(kwargs['log_mask'], '******')
        logger.info(f"Executing shell command: {log_cmd} in {self._cwd}")
        
        # Use provided timeout or default
        exec_timeout = timeout if timeout is not None else self.TIMEOUT_SECONDS
        
        # Magic string to capture CWD after execution
        cwd_marker = "___CWD_CAPTURE___="
        
        # Construct command to run user input, capture return code, print CWD, then exit with original return code
        # We use \n to separate commands to handle comments in the user input
        full_command = f"{command}\nRET=$?; echo '{cwd_marker}'$PWD; exit $RET"

        try:
            process = await asyncio.create_subprocess_shell(
                full_command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self._cwd,
                executable="/bin/bash",
                env=self._get_env()
            )
            
            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    process.communicate(), 
                    timeout=exec_timeout
                )
            except asyncio.TimeoutError:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                return {
                    "error": f"Command timed out after {exec_timeout} seconds",
                    "returncode": -1,
                    "cwd": self._cwd
                }
            
            stdout_str = stdout_bytes.decode('utf-8', errors='replace')
            stderr_str = stderr_bytes.decode('utf-8', errors='replace')
            
            # Clean ANSI codes and null bytes
            stdout_str = self._sanitize_output(stdout_str)
            stderr_str = self._sanitize_output(stderr_str)
            
            # Parse out the new CWD and clean stdout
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
            
            # Truncate output if too long to preserve context window
            if len(clean_stdout) > self.MAX_OUTPUT_LENGTH:
                clean_stdout = clean_stdout[:self.MAX_OUTPUT_LENGTH] + "\n... [Output Truncated]"
            
            if len(stderr_str) > self.MAX_OUTPUT_LENGTH:
                stderr_str = stderr_str[:self.MAX_OUTPUT_LENGTH] + "\n... [Output Truncated]"

            return {
                "stdout": clean_stdout.strip(),
                "stderr": stderr_str.strip(),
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

    async def execute_sudo(self, command: str) -> Dict[str, Any]:
        """Execute command with sudo privileges using configured password."""
        from apex_sentinel.core.config import settings
        
        if not settings.root_password:
            return {"error": "Root password not configured", "returncode": -1, "cwd": self._cwd}
            
        # Construct sudo command: echo password | sudo -S -p '' command
        # -S reads password from stdin, -p '' suppresses the prompt
        sudo_cmd = f"echo '{settings.root_password}' | sudo -S -p '' {command}"
        
        return await self.execute(sudo_cmd, log_mask=settings.root_password)

    async def stream_execute(self, command: str):
        """Execute command and yield output line by line."""
        logger.info(f"Streaming shell command: {command}")
        process = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=self._cwd,
            executable="/bin/bash",
            env=self._get_env()
        )
        
        queue = asyncio.Queue()
        
        async def read_stream(stream, channel):
            while True:
                line = await stream.readline()
                if not line: break
                await queue.put((channel, line.decode('utf-8', errors='replace').rstrip()))
        
        asyncio.create_task(read_stream(process.stdout, "stdout"))
        asyncio.create_task(read_stream(process.stderr, "stderr"))
        
        while True:
            try:
                if process.returncode is not None and queue.empty(): break
                channel, line = await asyncio.wait_for(queue.get(), timeout=0.1)
                yield {"type": "output", "channel": channel, "text": line}
            except asyncio.TimeoutError:
                if process.returncode is None:
                    try: await asyncio.wait_for(process.wait(), timeout=0.001)
                    except: pass
                elif queue.empty(): break
        
        yield {"type": "result", "returncode": process.returncode}

    def validate_input(self, command: str = None, **kwargs) -> bool:
        return bool(command and isinstance(command, str) and command.strip())
