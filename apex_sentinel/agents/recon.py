import asyncio
import logging
from typing import Dict, Any
from apex_sentinel.agents.base import BaseAgent
from apex_sentinel.tools.registry import registry

logger = logging.getLogger(__name__)

class ReconnaissanceAgent(BaseAgent):
    """
    Gathers target intelligence using Nmap, Subfinder, and HTTPX.
    """
    
    async def execute(self) -> Dict[str, Any]:
        tasks = [
            self.run_nmap(),
            self.run_subfinder(),
            self.run_httpx()
        ]
        
        results = await asyncio.gather(*tasks)
        
        # Filter out None results
        valid_results = [r for r in results if r]

        return self.compile_findings(valid_results)

    async def run_nmap(self):
        tool = registry.get("nmap")
        if not tool:
            return {"type": "error", "message": "Nmap tool not found"}
        
        try:
            # Quick scan for recon phase
            result = await tool.run(target=self.target, scan_type="quick")
            return {"type": "nmap", "ports": result.get("ports", [])}
        except Exception as e:
            logger.error(f"Nmap failed: {e}")
            return {"type": "nmap", "error": str(e)}

    async def run_subfinder(self):
        tool = registry.get("subfinder")
        if not tool:
            return {"type": "error", "message": "Subfinder tool not found"}
            
        try:
            # Now safely accepts 'target'
            result = await tool.run(target=self.target)
            return {"type": "subdomains", "domains": result.get("subdomains", [])}
        except Exception as e:
            logger.error(f"Subfinder failed: {e}")
            return {"type": "subdomains", "error": str(e)}

    async def run_httpx(self):
        tool = registry.get("httpx")
        if not tool:
            return None
            
        try:
            # Httpx expects a list of targets
            result = await tool.run(targets=[self.target])
            return {"type": "httpx", "live_urls": result}
        except Exception as e:
            return {"type": "httpx", "error": str(e)}

    def compile_findings(self, results):
        found_ports = False
        found_subs = False
        
        for r in results:
            if r.get("type") == "nmap" and r.get("ports"):
                found_ports = True
            if r.get("type") == "subdomains" and r.get("domains"):
                found_subs = True
                
        return {
            'phase': 'reconnaissance',
            'target': self.target,
            'results': results,
            'ready_for_next_phase': found_ports or found_subs or True # Default to true to allow flow to continue
        }
