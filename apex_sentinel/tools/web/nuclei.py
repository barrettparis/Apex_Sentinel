import asyncio
import subprocess
import re
from typing import Dict, Any, List
from pydantic import BaseModel, Field
from apex_sentinel.tools.base import BaseTool

class NucleiConfig(BaseModel):
    target: str = Field(..., description="Target URL or host")
    options: str = Field("", description="Additional nuclei flags")

class NucleiTool(BaseTool):
    tool_name = "nuclei"
    config_model = NucleiConfig
    
    async def execute(self, target: str, options: str = "") -> Dict[str, Any]:
        """Execute nuclei scan"""
        # Local import to avoid circular dependency
        from apex_sentinel.tools.registry import registry
        
        # Get shell tool instance from registry
        shell_tool = registry.get("shell")
        
        if not shell_tool:
            return {"error": "Shell tool not available"}

        try:
            # Build command
            # Nuclei command structure: nuclei -target <target> [options]
            cmd_parts = ["nuclei", "-target", target]
            if options:
                cmd_parts.extend(options.split())
            
            command = " ".join(cmd_parts)
            
            # Use the shell_tool to execute the command
            result = await shell_tool.execute(command)
            
            # Parse results from stdout
            findings = self._parse_output(result.get("stdout", ""))
            
            return {
                "success": result.get("exit_code", 1) == 0,
                "output": result.get("stdout", ""),
                "error": result.get("stderr", ""),
                "findings": findings,
                "command": command
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "command": "nuclei -target " + target + (" " + options if options else "") # Reconstruct command for error reporting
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


# Register the tool with the global registry
registry.register_tool(NucleiTool())
