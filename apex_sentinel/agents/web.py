import asyncio
import logging
from typing import Dict, Any, List
from apex_sentinel.agents.base import BaseAgent
from apex_sentinel.tools.registry import registry
from apex_sentinel.core.detection import AdvancedVulnerabilityDetector

logger = logging.getLogger(__name__)

class WebVulnerabilityAgent(BaseAgent):
    """
    Identifies web application vulnerabilities using Nuclei, Skipfish, and HTTPX.
    """
    
    def __init__(self, target: str, recon_data: dict):
        super().__init__(target)
        self.recon_data = recon_data
        self.detector = AdvancedVulnerabilityDetector()

    async def execute(self) -> Dict[str, Any]:
        # Determine targets from recon data (e.g., subdomains)
        targets = [self.target]
        if self.recon_data and 'results' in self.recon_data:
            for res in self.recon_data['results']:
                if res.get('type') == 'subdomains' and res.get('domains'):
                    targets.extend(res['domains'])
        
        # Deduplicate
        targets = list(set(targets))
        
        tasks = [
            self.run_nuclei(targets),
            self.run_skipfish(self.target), # Skipfish usually runs on main target
            self.run_httpx(targets)
        ]
        
        results = await asyncio.gather(*tasks)
        
        # Filter valid results
        valid_results = [r for r in results if r and "error" not in r]
        
        # Analyze findings with AI detector
        findings = await self.detector.detect_vulnerabilities({
            "target": self.target,
            "web_results": valid_results
        })

        return {
            'phase': 'web_vulnerabilities',
            'findings': findings,
            'raw_results': valid_results
        }

    async def run_nuclei(self, targets: List[str]):
        tool = registry.get("nuclei")
        if not tool:
            return {"error": "Nuclei tool not found"}
        
        all_vulns = []
        # Run nuclei on each target (or pass list if tool supports it, currently tool takes single target)
        # For efficiency in this demo, we'll just run on the main target and maybe top 3 subdomains
        scan_targets = targets[:3] 
        
        for t in scan_targets:
            try:
                # Run critical and high severity templates
                result = await tool.run(target=t, templates="cves,vulnerabilities")
                if result.get("vulnerabilities"):
                    all_vulns.extend(result["vulnerabilities"])
            except Exception as e:
                logger.error(f"Nuclei failed on {t}: {e}")

        return {"type": "nuclei", "vulnerabilities": all_vulns}

    async def run_skipfish(self, target: str):
        tool = registry.get("skipfish")
        if not tool:
            return {"error": "Skipfish tool not found"}
            
        try:
            # Skipfish can be slow, so we might limit this or run it in background in real prod
            return await tool.run(target=target)
        except Exception as e:
            logger.error(f"Skipfish failed: {e}")
            return {"error": str(e)}

    async def run_httpx(self, targets: List[str]):
        tool = registry.get("httpx")
        if not tool:
            return {"error": "HTTPX tool not found"}
            
        try:
            return await tool.run(targets=targets)
        except Exception as e:
            logger.error(f"HTTPX failed: {e}")
            return {"error": str(e)}
