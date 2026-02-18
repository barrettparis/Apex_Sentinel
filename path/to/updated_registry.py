import os
import json
import logging
from typing import Dict, Any
from apex_sentinel.tools.base import BaseTool
from .shell import ShellTool
from .network.nmap import NmapTool
from .web.subfinder import SubfinderTool
from .web.httpx import HttpxTool
from .web.nuclei import NucleiTool

logger = logging.getLogger(__name__)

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
            "commix", "subfinder", "nmap_tool", "nmap-client", "nmap-agent",
            "nmap-script", "nmap-scripting", "nmap-scripting-client",
            "nmap-scripting-agent", "nmap-scripting-client", "nmap-scripting"
        ]
        return any(keyword in name.lower() for keyword in security_keywords)

    def _create_tool_instance(self, name: str, path: str) -> BaseTool:
        """Create a tool instance for a discovered tool"""
        class DiscoveredTool(BaseTool):
            tool_name = name

            async def execute(self, **kwargs) -> Dict[str, Any]:
                shell_tool = ShellTool()
                return await shell_tool.execute(f"{path} {' '.join(kwargs.get('args', []))}")

        return DiscoveredTool()

    def get(self, tool_name: str) -> BaseTool:
        """Get a tool by name"""
        return self._tools.get(tool_name)

    def save_registry(self):
        """Save the registry state to a JSON file"""
        registry_data = {
            "tools": list(self._tools.keys())
        }
        with open(os.path.expanduser("~/.apex_sentinel/tools_registry.json"), "w") as f:
            json.dump(registry_data, f, indent=2)

    def load_registry(self):
        """Load the registry state from a JSON file"""
        try:
            with open(os.path.expanduser("~/.apex_sentinel/tools_registry.json"), "r") as f:
                registry_data = json.load(f)
                
                # Restore actual tool instances
                for tool_name in registry_data.get("tools", []):
                    if tool_name not in self._tools:
                        # Try to create the tool instance
                        self._tools[tool_name] = self._create_tool_instance(tool_name, tool_name)
                
                print(f"Loaded registry with {len(registry_data['tools'])} tools")
        except FileNotFoundError:
            print("No existing registry found")
        except json.JSONDecodeError as e:
            print(f"Error loading registry: {e}")

# Create and export a global registry instance
registry = ToolRegistry()
registry.load_registry()
