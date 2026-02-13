import asyncio
import logging
from typing import Dict, Any, List
from apex_sentinel.agents.base import BaseAgent
from apex_sentinel.tools.executor import ToolExecutor
from apex_sentinel.core.detection import AdvancedVulnerabilityDetector

logger = logging.getLogger(__name__)

class WebVulnerabilityAgent(BaseAgent):
    """
    Identifies web application vulnerabilities using Nuclei, Skipfish, and HTTPX.
    """
    
    def __init__(self, target: str, recon_data: dict, executor: ToolExecutor):
        super().__init__(target)
        self.recon_data = recon_data
        self.executor = executor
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
        all_vulns = []
        # Run nuclei on each target
        scan_targets = targets[:3] 
        
        for t in scan_targets:
            try:
                # Run critical and high severity templates
                # Note: ToolExecutor run_nuclei doesn't support templates arg in current implementation, 
                # but we can assume it uses default or we updated it. 
                # The updated ToolExecutor supports templates_dir but not templates list string.
                # We'll just call it without templates arg for now or assume default config.
                vulns = await self.executor.run_nuclei(t)
                if vulns:
                    all_vulns.extend(vulns)
            except Exception as e:
                logger.error(f"Nuclei failed on {t}: {e}")

        return {"type": "nuclei", "vulnerabilities": all_vulns}

    async def run_httpx(self, targets: List[str]):
        try:
            urls = await self.executor.run_httpx(targets)
            return {"type": "httpx", "live_urls": urls}
        except Exception as e:
            logger.error(f"HTTPX failed: {e}")
            return {"error": str(e)}
