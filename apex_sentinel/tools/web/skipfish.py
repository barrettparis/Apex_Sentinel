import asyncio
import subprocess
from typing import Dict, Any
from apex_sentinel.tools.base import BaseTool

class SkipfishTool(BaseTool):
    name = "skipfish"
    
    async def execute(self, target: str, options: str = "") -> Dict[str, Any]:
        """Execute skipfish scan"""
        try:
            # Build command
            cmd = ["skipfish", target]
            if options:
                cmd.extend(options.split())
            
            # Run skipfish
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            return {
                "success": process.returncode == 0,
                "stdout": stdout.decode(),
                "stderr": stderr.decode(),
                "command": " ".join(cmd)
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "command": " ".join(cmd)
            }

    def check_available(self) -> bool:
        """Check if skipfish is available"""
        try:
            subprocess.run(["skipfish", "-h"], capture_output=True, check=True)
            return True
        except:
            return False
