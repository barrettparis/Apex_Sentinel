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
            # First, run a fast masscan sweep if available to discover ports quickly.
            masscan_result = await self.executor.run_masscan(
                self.target, ports="1-1000", rate=2000
            )

            # Then, run a deep Nmap scan (version detection, scripts) on the same target.
            result = await self.executor.run_nmap(
                self.target, options="-sV -sC --top-ports 1000"
            )
            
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
            
            # Merge open ports from masscan (if any) to enhance visibility
            open_ports = { (p["port"], p.get("service")) for p in result.get("open_ports", []) }
            for mp in masscan_result.get("open_ports", []):
                key = (mp.get("port"), mp.get("proto"))
                if key not in open_ports:
                    findings.append({
                        "type": "Open Port (masscan)",
                        "title": f"Open Port {mp.get('port')}/{mp.get('proto')}",
                        "severity": "INFO",
                        "description": f"Masscan detected {mp.get('port')}/{mp.get('proto')} on {mp.get('host')}",
                        "location": f"{mp.get('host')}:{mp.get('port')}",
                    })

            # Check for specific high-risk ports (from Nmap baseline)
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
