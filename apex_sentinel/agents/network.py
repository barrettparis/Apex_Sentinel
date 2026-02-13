import asyncio
import logging
from typing import Dict, Any
from apex_sentinel.agents.base import BaseAgent
from apex_sentinel.tools.registry import registry

logger = logging.getLogger(__name__)

class NetworkScanAgent(BaseAgent):
    """
    Performs deep network analysis and service versioning.
    """
    
    async def execute(self) -> Dict[str, Any]:
        tool = registry.get("nmap")
        if not tool:
            return {'phase': 'network_scan', 'error': 'Nmap tool not found'}

        try:
            # Deep scan: Version detection (-sV), Default scripts (-sC)
            # We scan top 1000 ports by default in the tool
            result = await tool.run(target=self.target, scan_type="version", ports="1-1000")
            
            findings = []
            if result.get("services"):
                for svc in result["services"]:
                    findings.append({
                        "type": "Service Detected",
                        "title": f"Service: {svc['name']}",
                        "severity": "INFO",
                        "description": f"Version: {svc.get('version', 'Unknown')}",
                        "location": f"Port {svc.get('port', '?')}"
                    })
            
            # Check for specific high-risk ports
            for port in result.get("ports", []):
                if port['number'] in [21, 23, 445, 3389]:
                    findings.append({
                        "type": "High Risk Port",
                        "title": f"High Risk Port Open: {port['number']}",
                        "severity": "MEDIUM",
                        "description": f"Port {port['number']} ({port['service']}) is open and often targeted.",
                        "location": f"Port {port['number']}"
                    })

            return {
                'phase': 'network_scan',
                'findings': findings,
                'raw_data': result
            }
        except Exception as e:
            logger.error(f"Network scan failed: {e}")
            return {'phase': 'network_scan', 'error': str(e)}
