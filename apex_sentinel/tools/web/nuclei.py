import asyncio
import subprocess
import re
from typing import Dict, Any, List
from apex_sentinel.tools.base import BaseTool

class NucleiTool(BaseTool):
    name = "nuclei"
    
    async def execute(self, target: str, options: str = "") -> Dict[str, Any]:
        """Execute nuclei scan"""
        try:
            # Build command
            cmd = ["nuclei", "-target", target]
            if options:
                cmd.extend(options.split())
            
            # Run nuclei
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            output = stdout.decode()
            
            # Parse results
            findings = self._parse_output(output)
            
            return {
                "success": process.returncode == 0,
                "output": output,
                "error": stderr.decode(),
                "findings": findings,
                "command": " ".join(cmd)
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "command": " ".join(cmd)
            }

    def _parse_output(self, output: str) -> List[Dict[str, Any]]:
        """Parse nuclei output for vulnerabilities"""
        findings = []
        
        # Parse nuclei output for vulnerabilities
        vuln_patterns = [
            (r"\[(high|medium|low|info)\] (.*)", "severity"),
            (r"(\[.*?\]) (.*)", "info")
        ]
        
        for line in output.splitlines():
            for pattern, severity in vuln_patterns:
                match = re.search(pattern, line)
                if match:
                    findings.append({
                        "severity": match.group(1).lower() if severity == "severity" else "info",
                        "description": match.group(2),
                        "line": line
                    })
                    break
        
        return findings
