import logging
from typing import Dict, Any
from apex_sentinel.agents.explorer import explorer_agent
from apex_sentinel.agents.scanner import scanner_agent

logger = logging.getLogger(__name__)

class Orchestrator:
    """
    Orchestrates the execution of multiple agents for a complete mission.
    """
    
    async def run_mission(self, target: str) -> Dict[str, Any]:
        logger.info(f"Starting mission for target: {target}")
        mission_report = {}
        
        # Phase 1: Explorer Agent (Recon & Port Scan)
        logger.info("Phase 1: Launching Explorer Agent")
        try:
            explorer_results = await explorer_agent(target)
            mission_report["explorer"] = explorer_results
        except Exception as e:
            logger.error(f"Explorer agent failed: {e}")
            mission_report["explorer"] = {"error": str(e)}
            
        # Phase 2: Scanner Agent (Web Vuln Scan)
        # In a real scenario, we might pass explorer results to scanner
        logger.info("Phase 2: Launching Scanner Agent")
        try:
            scanner_results = await scanner_agent(target)
            mission_report["scanner"] = scanner_results
        except Exception as e:
            logger.error(f"Scanner agent failed: {e}")
            mission_report["scanner"] = {"error": str(e)}
            
        logger.info("Mission complete")
        return mission_report
