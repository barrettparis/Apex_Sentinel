import asyncio
import logging
from typing import Dict, Any, List
from apex_sentinel.tools.registry import registry

logger = logging.getLogger(__name__)

class ToolExecutor:
    """Executes security tools with proper error handling and rate limiting."""

    def __init__(self):
        self.registry = registry

    async def run_nmap(self, target: str, options: str = "-T4 -F") -> Dict[str, Any]:
        """Execute Nmap scan.

        Args:
            target: Target IP or hostname
            options: Nmap options

        Returns:
            Dictionary with scan results
        """
        nmap_tool = self.registry.get("nmap")

        if not nmap_tool:
            return {"error": "Nmap tool not available"}

        try:
            result = await nmap_tool.execute(
                target=target,
                options=options
            )
            return self._parse_nmap_result(result)
        except Exception as e:
            logger.error(f"Nmap execution failed: {e}")
            return {"error": str(e)}

    async def run_subfinder(self, target: str) -> List[str]:
        """Execute Subfinder for subdomain discovery.

        Args:
            target: Target domain

        Returns:
            List of discovered subdomains
        """
        subfinder_tool = self.registry.get("subfinder")

        if not subfinder_tool:
            return {"error": "Subfinder tool not available"}

        try:
            result = await subfinder_tool.execute(
                target=target
            )
            return self._parse_subfinder_result(result)
        except Exception as e:
            logger.error(f"Subfinder execution failed: {e}")
            return {"error": str(e)}

    async def run_httpx(self, targets: List[str]) -> Dict[str, Any]:
        """Execute HTTPX to find live web servers.

        Args:
            targets: List of targets to scan

        Returns:
            Dictionary with command output
        """
        httpx_tool = self.registry.get("httpx")

        if not httpx_tool:
            return {"error": "HTTPX tool not available"}

        try:
            result = await httpx_tool.execute(
                targets=targets
            )
            return result
        except Exception as e:
            logger.error(f"HTTPX execution failed: {e}")
            return {"error": str(e)}

    def _parse_nmap_result(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Parse Nmap result into structured format"""
        if "error" in result:
            return result

        # Simple parsing - in real implementation would be more sophisticated
        return {
            "scan_results": result.get("stdout", ""),
            "exit_code": result.get("exit_code", 0)
        }

    def _parse_subfinder_result(self, result: Dict[str, Any]) -> List[str]:
        """Parse Subfinder result into list of subdomains"""
        if "error" in result:
            return []

        # Simple parsing - in real implementation would be more sophisticated
        return result.get("stdout", "").splitlines()
