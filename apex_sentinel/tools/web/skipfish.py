import asyncio
import subprocess
import re
from typing import Dict, Any, List
from apex_sentinel.tools.base import BaseTool

class SkipfishTool(BaseTool):
    name = "skipfish"
    
    async def execute(self, target: str, options: str = "") -> Dict[str, Any]:
        """Execute skipfish scan"""
        try:
            # Build command
            cmd = ["skipfish", "-o", f"/tmp/skipfish_{target}", target]
            if options:
                cmd.extend(options.split())
            
            # Run skipfish
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            output = stdout.decode()
            
            # Parse results
            findings = self._parse_results(output)
            
            return {
                "success": process.returncode == 0,
                "findings": findings,
                "output": output,
                "error": stderr.decode(),
                "command": " ".join(cmd)
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "command": " ".join(cmd)
            }

    def _parse_results(self, output: str) -> List[Dict[str, Any]]:
        """Parse skipfish output for vulnerabilities"""
        findings = []
        
        # Extract vulnerabilities using regex
        vuln_patterns = [
            (r"WARNING: (.*)", "warning"),
            (r"ERROR: (.*)", "error"),
            (r"VULNERABILITY: (.*)", "vulnerability"),
            (r"INFO: (.*)", "info")
        ]
        
        for line in output.splitlines():
            for pattern, severity in vuln_patterns:
                match = re.search(pattern, line)
                if match:
                    findings.append({
                        "severity": severity,
                        "description": match.group(1),
                        "line": line
                    })
                    break
        
        return findings
