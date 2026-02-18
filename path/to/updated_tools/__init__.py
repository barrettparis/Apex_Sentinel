import asyncio
from typing import Dict, Any
from apex_sentinel.tools.base import BaseTool
from apex_sentinel.tools.registry import ToolRegistry
from apex_sentinel.tools.network.nmap import NmapTool
from apex_sentinel.tools.nuclei import NucleiTool
from apex_sentinel.tools.httpx import HttpxTool
from apex_sentinel.tools.subfinder import SubfinderTool
from apex_sentinel.tools.vulnerability import VulnerabilityTool

# --------------------------
# Tool Registry
# --------------------------
class ToolRegistry:
    """Manages all registered security tools."""
    
    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}
        self._load_tools()
    
    def _load_tools(self):
        """Load tools from actual installed locations."""
        # Register built-in tools
        self._tools["shell"] = ShellTool()
        self._tools["nmap"] = NmapTool()
        self._tools["subfinder"] = SubfinderTool()
        self._tools["httpx"] = HttpxTool()
        self._tools["nuclei"] = NucleiTool()

        # Discover additional tools
        self._discover_installed_tools()

    def _discover_installed_tools(self):
        """Discover additional tools from system paths."""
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
        """Check if a tool name matches known security tools."""
        security_keywords = [
            "nmap", "subfinder", "nuclei", "httpx", "ssh", "ssh2",
            "ssh-agent", "ssh-rsa", "ssh-rsa-aes",
            "ssh-rsa-bonjour", "ssh-rsa-bits", "ssh-rsa-key",
            "ssh-keygen", "ssh-config", "ssh-config-file",
            "tcpdump", "tcpdump-agent", "tcpdump-config",
            "wireshark", "wireshark-agent", "nmap-agent", "nmap-config"
        ]
        return any(keyword in name.lower() for keyword in security_keywords)

    def _create_tool_instance(self, name: str, path: str) -> BaseTool:
        """Create a tool instance for a discovered tool."""
        class DiscoveredTool(BaseTool):
            tool_name = name
            
            async def execute(self, **kwargs) -> Dict[str, Any]:
                shell_tool = registry.get("shell")
                
                if not shell_tool:
                    return {"error": "Shell tool not available"}
                
                try:
                    result = await shell_tool.execute(command, **kwargs)
                    return result
                except Exception as e:
                    logger.error(f"Shell execution failed: {e}")
                    return {"error": str(e)}
        return DiscoveredTool()

# --------------------------
# Shell Tool
# --------------------------
class ShellTool(BaseTool):
    """Shell tool for executing commands."""
    
    tool_name = "shell"
    
    async def execute(self, targets: List[str]) -> Dict[str, Any]:
        """Execute shell commands."""
        try:
            result = await registry.get_tool_exec(targets)
            return result
        except Exception as e:
            logger.error(f"Shell execution failed: {e}")
            return {"error": str(e)}

# --------------------------
# Nmap Tool
# --------------------------
class NmapTool(BaseTool):
    """Nmap network scanning tool."""
    
    tool_name = "nmap"
    
    async def execute(self, target: str, options: str = "-T4 -Pn") -> Dict[str, Any]:
        """Execute Nmap scan."""
        command = f"nmap {options} {target}"
        try:
            result = await registry.get_tool_exec(command)
            return parse_nmap_output(target, result)
        except Exception as e:
            logger.error(f"Nmap execution failed: {e}")
            return {"error": str(e)}

# --------------------------
# Subfinder Tool
# --------------------------
class SubfinderTool(BaseTool):
    """Subfinder subdomain discovery tool."""
    
    tool_name = "subfinder"
    
    async def execute(self, domain: str) -> Dict[str, Any]:
        """Execute Subfinder for subdomain discovery."""
        command = f"subfinder -d {domain} -silent"
        try:
            result = await registry.get_tool_exec(command)
            return result
        except Exception as e:
            logger.error(f"Subfinder execution failed: {e}")
            return {"error": str(e)}

# --------------------------
# Nuclei Tool
# --------------------------
class NucleiTool(BaseTool):
    """Nuclei vulnerability scanner."""
    
    tool_name = "nuclei"
    
    async def execute(self, target: str) -> Dict[str, Any]:
        """Execute Nuclei scan."""
        command = f"nuclei -silent -target {target}"
        try:
            result = await registry.get_tool_exec(command)
            return parse_nuclei_result(result)
        except Exception as e:
            logger.error(f"Nuclei scan failed: {e}")
            return {"error": str(e)}

# --------------------------
# HTTPX Tool
# --------------------------
class HttpxTool(BaseTool):
    """HTTPX web server discovery tool."""
    
    tool_name = "httpx"
    
    async def execute(self, targets: List[str]) -> Dict[str, Any]:
        """Execute HTTPX to find live web servers."""
        command = f"httpx -silent -follow-redirects -timeout 5 {targets}"
        try:
            result = await registry.get_tool_exec(command)
            return result
        except Exception as e:
            logger.error(f"HTTPX execution failed: {e}")
            return {"error": str(e)}

# --------------------------
# Vulnerability Tool
# --------------------------
class VulnerabilityTool(BaseTool):
    """Vulnerability tool for parsing Nmap results."""
    
    tool_name = "vulnerability"
    
    async def execute(self, target: str, options: str = "-T4 -Pn") -> Dict[str, Any]:
        """Execute Nmap scan and parse vulnerabilities."""
        try:
            cmd = f"nmap {options} {target}"
            result = await registry.get_tool_exec(cmd)
            return parse_nmap_output(target, result)
        except Exception as e:
            logger.error(f"Vulnerability scan failed: {e}")
            return {"error": str(e)}

# --------------------------
# Registry Tool
# --------------------------
class RegistryTool(BaseTool):
    """Registry tool for managing tool configurations."""
    
    tool_name = "registry"
    
    async def get(self, tool_name: str) -> BaseTool:
        """Get a tool by name."""
        if tool_name == "shell":
            return ShellTool()
        elif tool_name == "nmap":
            return NmapTool()
        elif tool_name == "subfinder":
            return SubfinderTool()
        elif tool_name == "httpx":
            return HttpxTool()
        elif tool_name == "nuclei":
            return NucleiTool()
        else:
            return None
