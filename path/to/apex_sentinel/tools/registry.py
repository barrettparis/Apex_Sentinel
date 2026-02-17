# Updated registry with improved structure and logging
import os
import json
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}
        self._load_tools()

    def _load_tools(self):
        """Load tools from actual installed locations with better structure"""
        common_paths = [
            os.path.join(os.getcwd(), "..", "tools"),
            os.path.join(os.getcwd(), "..", "src"),
            os.path.join(os.getcwd(), "..", "data"),
            os.path.join(os.getcwd(), "..", "config"),
            os.path.join(os.getcwd(), "..", "scripts")
        ]

        for path in common_paths:
            if os.path.exists(path):
                for item in os.listdir(path):
                    full_path = os.path.join(path, item)
                    if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
                        self._tools[item] = self._create_tool_instance(item, full_path)

    def _create_tool_instance(self, name: str, path: str) -> BaseTool:
        """Create a tool instance for a discovered tool with better error handling"""
        class DiscoveredTool(BaseTool):
            tool_name = name

            async def execute(self, **kwargs) -> Dict[str, Any]:
                try:
                    shell_tool = registry.get("shell")
                    if not shell_tool:
                        logger.error(f"Shell tool not found for {name}")
                        return {"error": f"Shell tool not available for {name}"}
                    
                    result = await shell_tool.execute(**kwargs)
                    return {"status": "success", "result": result}
                except Exception as e:
                    logger.error(f"Error executing {name}: {e}")
                    return {"status": "failed", "error": str(e)}

        return DiscoveredTool()

    def get(self, tool_name: str) -> BaseTool:
        """Get a tool by name with better error handling"""
        tool = self._tools.get(tool_name)
        if tool:
            return tool.execute(**self._get_parameters(tool))
        return {"error": f"Tool {tool_name} not found"}

    def _get_parameters(self, tool: BaseTool) -> Dict[str, Any]:
        """Extract parameters needed for execution"""
        return {"args": tool._get_args(tool)}

    def save_registry(self):
        """Save the registry state to a JSON file with better formatting"""
        registry_data = {
            "tools": list(self._tools.keys()),
            "logs": self._collect_logs()
        }
        with open(os.path.expanduser("~/.apex_sentinel/registry.json"), "w") as f:
            json.dump(registry_data, f, indent=2)

    def load_registry(self):
        """Load the registry state from a JSON file with better error handling"""
        try:
            with open(os.path.expanduser("~/.apex_sentinel/tools_registry.json"), "r") as f:
                data = json.load(f)
                self._tools = {k: self._create_tool_instance(v, k) for k, v in data["tools"].items()}
                self._collect_logs()
                logger.info(f"Registry loaded with {len(data['tools'])} tools")
        except Exception as e:
            logger.error(f"Failed to load registry: {e}")

    def _collect_logs(self) -> Dict[str, Any]:
        """Collect logs from executed tools"""
        logs = {}
        for tool in self._tools.values():
            logs[tool.tool_name] = tool._collect_logs(tool)
        logger.info("Collected logs from all tools")
        return logs

# Add more methods for better logging and error handling
