from typing import Dict, List, Optional, Type
from apex_sentinel.tools.base import BaseTool

# Import available tools
from apex_sentinel.tools.shell import ShellTool
from apex_sentinel.tools.network.nmap import NmapTool
from apex_sentinel.tools.exploitation.metasploit import MetasploitTool
from apex_sentinel.tools.web.subfinder import SubfinderTool
from apex_sentinel.tools.web.httpx import HttpxTool
from apex_sentinel.tools.web.nuclei import NucleiTool
from apex_sentinel.tools.web.skipfish import SkipfishTool

class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}
    
    def register(self, tool: BaseTool):
        self._tools[tool.name] = tool
    
    def get(self, name: str) -> Optional[BaseTool]:
        return self._tools.get(name)
    
    def list_tools(self) -> List[str]:
        return list(self._tools.keys())

    def register_tool(self, name: str, tool_class: Type[BaseTool]):
        """Register a new tool with the registry."""
        tool_instance = tool_class()
        self._tools[name] = tool_instance
        return tool_instance

    def unregister_tool(self, name: str):
        """Unregister a tool from the registry."""
        if name in self._tools:
            del self._tools[name]

# Global registry instance
registry = ToolRegistry()

# Register tools
registry.register(ShellTool())
registry.register(NmapTool())
registry.register(MetasploitTool())
registry.register(SubfinderTool())
registry.register(HttpxTool())
registry.register(NucleiTool())
registry.register(SkipfishTool())
