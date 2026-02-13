import logging
import asyncio
from typing import Dict, Any
from apex_sentinel.agents.base import BaseAgent
from apex_sentinel.tools.registry import registry

logger = logging.getLogger(__name__)

class DataExfiltrationAgent(BaseAgent):
    """
    Verifies access to sensitive data using acquired credentials.
    """
    
    def __init__(self, creds: Dict[str, Any]):
        super().__init__("") # Target is implied by creds context
        self.creds = creds

    async def execute(self) -> Dict[str, Any]:
        findings = []
        
        # If we have credentials, try to list files or access a protected resource
        if self.creds:
            username = self.creds.get('username')
            password = self.creds.get('password')
            target_url = self.creds.get('target_url') # Assuming auth agent passes this
            
            if target_url:
                # Use HTTPX or Curl via Shell to verify access
                shell = registry.get("shell")
                if shell:
                    # Try to access a common protected endpoint
                    cmd = f"curl -s -u {username}:{password} {target_url}/admin"
                    result = await shell.execute(cmd)
                    
                    if "200 OK" in result.get("stdout", "") or "dashboard" in result.get("stdout", "").lower():
                         findings.append({
                            "type": "Data Access Verification",
                            "title": "Admin Access Confirmed",
                            "severity": "CRITICAL",
                            "description": f"Successfully accessed admin panel at {target_url}/admin using acquired credentials.",
                            "location": target_url
                        })
            else:
                 # Just report the potential
                 findings.append({
                    "type": "Potential Exfiltration",
                    "title": "Valid Credentials Acquired",
                    "severity": "HIGH",
                    "description": f"Credentials for {username} were found. Manual verification recommended.",
                    "location": "Auth"
                })
            
        return {
            'phase': 'data_exfiltration',
            'findings': findings
        }
