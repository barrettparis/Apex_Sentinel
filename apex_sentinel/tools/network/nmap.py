import asyncio
import logging
from typing import Dict, Any, List, Literal
from pydantic import BaseModel, Field
import uuid # Needed for generating UUIDs in parse_output
from datetime import datetime # Needed for timestamp
from apex_sentinel.tools.base import BaseTool
from apex_sentinel.tools.registry import registry

logger = logging.getLogger(__name__)

class NmapConfig(BaseModel):
    target: str = Field(..., description="Target IP or Domain")
    profile: Literal["quick", "service", "full", "stealth"] = Field("quick", description="Scan intensity")
    ports: str = Field("1-1000", description="Port range (e.g., 80,443)")
    sudo: bool = Field(False, description="Run with root privileges")
    extra_flags: str = Field("", description="Additional raw nmap flags")

class NmapTool(BaseTool):
    """
    Nmap network scanning tool.
    """
    
    tool_name = "nmap"
    category = "Recon"

    @property
    def config_model(self):
        return NmapConfig
    
    async def execute(self, target: str, options: str = "-T4 -F") -> Dict[str, Any]:
        """
        Execute Nmap scan.
        
        Args:
            target: Target IP or hostname
            options: Nmap options
            
        Returns:
            Dictionary with command output
        """
        command = f"nmap {options} {target}"
        
        try:
            # Get shell tool instance from registry
            shell_tool = registry.get("shell")
            
            if not shell_tool:
                return {"error": "Shell tool not available"}
            
            result = await shell_tool.execute(command)
            return result
        except Exception as e:
            logger.error(f"Nmap execution failed: {e}")
            return {"error": str(e)}


    @staticmethod
    def parse_output(target: str, output: str, timestamp: str) -> List[Dict[str, Any]]:
        """Helper to extract vulnerabilities from Nmap output.
           This is a simplified parser and should be enhanced for full Nmap XML output.
        """
        new_vulns = []
        for line in output.splitlines():
            # Example: "22/tcp open  ssh"
            # Example: "80/tcp open  http Apache httpd 2.4.41 ((Ubuntu))"
            if '/tcp' in line and 'open' in line:
                parts = line.split()
                if len(parts) < 2:
                    continue # Not enough parts to be a valid port line
                
                port_and_proto = parts[0]
                state = parts[1] # Should be 'open'
                service = 'unknown'
                
                # Try to extract service name
                service_match = next((p for p in parts[2:] if not p.startswith('(')), None)
                if service_match:
                    service = service_match.split('/')[0] # Take first part if like http/tcp
                
                new_vulns.append({
                    'id': str(uuid.uuid4())[:8],
                    'title': f"Open Port {port_and_proto} ({service})",
                    'severity': 'MEDIUM',
                    'target': target,
                    'description': f"Port {port_and_proto} is open running {service}. Potential entry point.",
                    'timestamp': timestamp
                })
        return new_vulns


# Register the tool with the global registry
registry.register_tool(NmapTool())
