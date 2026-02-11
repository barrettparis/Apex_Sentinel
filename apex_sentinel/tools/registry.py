from typing import Dict, List, Optional
from apex_sentinel.tools.base import BaseTool

class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}
    
    def register(self, tool: BaseTool):
        self._tools[tool.name] = tool
    
    def get(self, name: str) -> Optional[BaseTool]:
        return self._tools.get(name)
    
    def list_tools(self) -> List[str]:
        return list(self._tools.keys())

# Global registry instance
registry = ToolRegistry()

# Register core system tools
from apex_sentinel.tools.shell import ShellTool
registry.register(ShellTool())
