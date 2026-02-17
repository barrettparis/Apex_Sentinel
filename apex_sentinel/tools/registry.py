import os
import subprocess
from typing import Dict, List, Optional, Type, Any
from apex_sentinel.tools.base import BaseTool
from apex_sentinel.tools.shell import ShellTool
from apex_sentinel.tools.network.nmap import NmapTool
from apex_sentinel.tools.web.subfinder import SubfinderTool
from apex_sentinel.tools.web.httpx import HttpxTool
from apex_sentinel.tools.web.nuclei import NucleiTool
from apex_sentinel.tools.web.skipfish import SkipfishTool

class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}
        self._load_tools()
    
    def _load_tools(self):
        """Load tools from actual installed locations"""
        # Register built-in tools
        self._tools["shell"] = ShellTool()
        self._tools["nmap"] = NmapTool()
        self._tools["subfinder"] = SubfinderTool()
        self._tools["httpx"] = HttpxTool()
        self._tools["nuclei"] = NucleiTool()
        self._tools["skipfish"] = SkipfishTool()
        
        # Discover additional tools
        self._discover_installed_tools()
    
    def _discover_installed_tools(self):
        """Discover tools actually installed on the system"""
        common_paths = [
            "/usr/bin",
            "/usr/local/bin",
            "/opt",
            "/home/tools",
            os.path.expanduser("~/.local/bin")
        ]
        
        for path in common_paths:
            if os.path.exists(path):
                for item in os.listdir(path):
                    full_path = os.path.join(path, item)
                    if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
                        # Check if it's a known security tool
                        if self._is_security_tool(item):
                            self._tools[item] = self._create_tool_instance(item, full_path)
    
    def _is_security_tool(self, name: str) -> bool:
        """Check if a tool name matches known security tools"""
        security_keywords = [
            "nmap", "subfinder", "nuclei", "sqlmap", "metasploit",
            "hydra", "nikto", "masscan", "whatweb", "sslscan",
            "commix", "dirb", "gobuster", "wfuzz", "burp",
            "bettercap", "aircrack", "wireshark", "tcpdump"
        ]
        return any(keyword in name.lower() for keyword in security_keywords)
    
    def _create_tool_instance(self, name: str, path: str) -> BaseTool:
        """Create a tool instance for a discovered tool"""
        # For now, we'll just create a generic shell tool wrapper
        # In a real implementation, we'd have specific tool classes
        class DiscoveredTool(BaseTool):
            tool_name = name  # Changed from 'name' to 'tool_name'
            
            async def execute(self, **kwargs) -> Dict[str, Any]:
                shell_tool = ShellTool()
                return await shell_tool.execute(f"{path} {' '.join(kwargs.get('args', []))}")
        
        return DiscoveredTool()
    
    def get(self, name: str) -> Optional[BaseTool]:
        return self._tools.get(name)
    
    def list_tools(self) -> List[str]:
        return list(self._tools.keys())

# Global registry instance
registry = ToolRegistry()
