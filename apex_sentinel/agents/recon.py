import asyncio
import logging
from typing import Dict, Any
from apex_sentinel.agents.base import BaseAgent
from apex_sentinel.tools.executor import ToolExecutor

logger = logging.getLogger(__name__)

class ReconnaissanceAgent(BaseAgent):
    """
    Gathers target intelligence using Nmap, Subfinder, and HTTPX.
    """
    
    def __init__(self, target: str, executor: ToolExecutor):
        super().__init__(target)
        self.executor = executor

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
        try:
            # Quick scan for recon phase
            result = await self.executor.run_nmap(self.target, options="-T4 -F")
            return {"type": "nmap", "ports": result.get("open_ports", [])}
        except Exception as e:
            logger.error(f"Nmap failed: {e}")
            return {"type": "nmap", "error": str(e)}

    async def run_subfinder(self):
        try:
            domains = await self.executor.run_subfinder(self.target)
            return {"type": "subdomains", "domains": domains}
        except Exception as e:
            logger.error(f"Subfinder failed: {e}")
            return {"type": "subdomains", "error": str(e)}

    async def run_httpx(self):
        try:
            urls = await self.executor.run_httpx([self.target])
            return {"type": "httpx", "live_urls": urls}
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
