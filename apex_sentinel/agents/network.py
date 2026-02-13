import asyncio
import logging
from typing import Dict, Any
from apex_sentinel.agents.base import BaseAgent
from apex_sentinel.tools.executor import ToolExecutor

logger = logging.getLogger(__name__)

class NetworkScanAgent(BaseAgent):
    """
    Performs deep network analysis and service versioning.
    """
    
    def __init__(self, target: str, executor: ToolExecutor):
        super().__init__(target)
        self.executor = executor

    async def execute(self) -> Dict[str, Any]:
        try:
            # Deep scan: Version detection (-sV), Default scripts (-sC)
            # We scan top 1000 ports by default
            result = await self.executor.run_nmap(self.target, options="-sV -sC --top-ports 1000")
            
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
            for port in result.get("open_ports", []):
                if port['port'] in [21, 23, 445, 3389]:
                    findings.append({
                        "type": "High Risk Port",
                        "title": f"High Risk Port Open: {port['port']}",
                        "severity": "MEDIUM",
                        "description": f"Port {port['port']} ({port['service']}) is open and often targeted.",
                        "location": f"Port {port['port']}"
                    })

            return {
                'phase': 'network_scan',
                'findings': findings,
                'raw_data': result
            }
        except Exception as e:
            logger.error(f"Network scan failed: {e}")
            return {'phase': 'network_scan', 'error': str(e)}
