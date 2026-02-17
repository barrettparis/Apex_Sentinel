import asyncio
import logging
import json
from typing import Dict, Any, List
from apex_sentinel.tools.registry import registry

logger = logging.getLogger(__name__)

class ToolExecutor:
    """
    Executes security tools with proper error handling and rate limiting.
    """
    
    def __init__(self):
        self.registry = registry
    
    async def run_nmap(self, target: str, options: str = "-T4 -F") -> Dict[str, Any]:
        """
        Execute Nmap scan.
        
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
        """
        Execute Subfinder for subdomain discovery.
        
        Args:
            target: Target domain
            
        Returns:
            List of discovered subdomains
        """
        subfinder_tool = self.registry.get("subfinder")
        
        if not subfinder_tool:
            return []
        
        try:
            result = await subfinder_tool.execute(
                domain=target
            )
            return self._parse_subfinder_result(result)
        except Exception as e:
            logger.error(f"Subfinder execution failed: {e}")
            return []
    
    async def run_httpx(self, targets: List[str]) -> List[str]:
        """
        Execute HTTPX to find live web servers.
        
        Args:
            targets: List of targets to scan
            
        Returns:
            List of live URLs
        """
        httpx_tool = self.registry.get("httpx")
        
        if not httpx_tool:
            return []
        
        try:
            result = await httpx_tool.execute(
                targets=targets
            )
            return self._parse_httpx_result(result)
        except Exception as e:
            logger.error(f"HTTPX execution failed: {e}")
            return []
    
    async def run_nuclei(self, target: str) -> List[Dict[str, Any]]:
        """
        Execute Nuclei vulnerability scanner.
        
        Args:
            target: Target URL or IP
            
        Returns:
            List of detected vulnerabilities
        """
        nuclei_tool = self.registry.get("nuclei")
        
        if not nuclei_tool:
            return []
        
        try:
            result = await nuclei_tool.execute(
                target=target
            )
            return self._parse_nuclei_result(result)
        except Exception as e:
            logger.error(f"Nuclei execution failed: {e}")
            return []
    
    def _parse_nmap_result(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Parse Nmap result into structured format"""
        parsed = {
            "open_ports": [],
            "services": [],
            "os": "Unknown"
        }
        
        if "stdout" in result:
            # Simple parsing logic - in real implementation, would parse XML/JSON output
            lines = result["stdout"].split("\n")
            for line in lines:
                if "/tcp" in line and "open" in line:
                    parts = line.split()
                    port_info = {
                        "port": int(parts[0].split("/")[0]),
                        "protocol": parts[0].split("/")[1],
                        "state": parts[1],
                        "service": parts[2] if len(parts) > 2 else "unknown"
                    }
                    parsed["open_ports"].append(port_info)
                elif "OS:" in line:
                    parsed["os"] = line.split("OS:")[1].strip()
        
        return parsed
    
    def _parse_subfinder_result(self, result: Dict[str, Any]) -> List[str]:
        """Parse Subfinder result"""
        if "stdout" in result:
            return [line.strip() for line in result["stdout"].split("\n") if line.strip()]
        return []
    
    def _parse_httpx_result(self, result: Dict[str, Any]) -> List[str]:
        """Parse HTTPX result"""
        if "stdout" in result:
            return [line.strip() for line in result["stdout"].split("\n") if line.strip()]
        return []
    
    def _parse_nuclei_result(self, result: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse Nuclei result"""
        vulns = []
        if "stdout" in result:
            lines = result["stdout"].split("\n")
            for line in lines:
                if "|" in line:
                    parts = [p.strip() for p in line.split("|")]
                    if len(parts) >= 4:
                        vuln = {
                            "type": parts[0],
                            "severity": parts[1],
                            "title": parts[2],
                            "location": parts[3]
                        }
                        vulns.append(vuln)
        return vulns
