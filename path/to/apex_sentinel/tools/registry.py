import os
import json
import logging
from typing import Dict, Any
from apex_sentinel.tools.base import BaseTool

logger = logging.getLogger(__name__)

class ToolRegistry:
    """
    Registry for managing tools.
    """
    
    tool_name = "base"
    
    tool_name_upper = tool_name.upper()
    
    @classmethod
    def get_tool(cls, name: str) -> BaseTool:
        """Get a tool by name"""
        if name == tool_name_upper:
            return cls._create_tool_instance(name, name)
        return None

    @classmethod
    def _load_tools(cls):
        """Load tools from installed locations"""
        common_paths = [
            os.path.join(os.getcwd(), "..", "tools"),
            os.path.join(os.getcwd(), "..", "src"),
            os.path.join(os.getcwd(), "..", "data"),
            os.path.join(os.getcwd(), "..", "scripts")
        ]

        for path in common_paths:
            if os.path.exists(path):
                for item in os.listdir(path):
                    full_path = os.path.join(path, item)
                    if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
                        # Check if it's a known security tool
                        if self._is_security_tool(item):
                            cls._tools[item] = cls._create_tool_instance(item, full_path)
                            logger.info(f"Loaded security tool: {item}")
                        else:
                            logger.info(f"Found potential security tool: {item}")
                            
                        # Restore actual tool instances
                        for tool_name, tool_class in registry.get_tools.items():
                            if tool_name == item:
                                tool = tool_class()
                                tool._tools[tool_name] = tool
                                logger.info(f"Restored tool: {tool_name}")
                                break
    
    def _is_security_tool(self, name: str) -> bool:
        """Check if a tool name matches known security tools"""
        security_keywords = [
            "nmap", "subfinder", "nuclei", "sqlmap", "metasploit",
            "hydra", "nikto", "masscan", "wfuzz", "burp",
            "aircrack", "wireshark", "tcpdump"
        ]
        return any(keyword in name.lower() for keyword in security_keywords)

    def get(self, tool_name: str) -> BaseTool:
        """Get a tool by name"""
        tool = self._tools.get(tool_name)
        if tool:
            return tool
        return self._create_tool_instance(tool_name, tool_name)
    
    def save_registry(self):
        """Save the registry state to a JSON file"""
        registry_data = {
            "tools": list(self._tools.keys()),
            "logs": self._collect_logs()
        }
        with open(os.path.expanduser("~/.apex_sentinel/tools_registry.json"), "w") as f:
            json.dump(registry_data, f, indent=2)

    def load_registry(self):
        """Load the registry state from a JSON file"""
        try:
            with open(os.path.expanduser("~/.apex_sentinel/tools_registry.json"), "r") as f:
                registry_data = json.load(f)
                
                # Restore actual tool instances
                for tool_name, tool_class in registry.get_tools.items():
                    if tool_name not in self._tools:
                        self._tools[tool_name] = tool_class()
                        logger.info(f"Loaded tool: {tool_name}")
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
