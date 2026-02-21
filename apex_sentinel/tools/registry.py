import os
import json
import logging
from typing import Dict, Any, List
from apex_sentinel.tools.base import BaseTool
from .shell import ShellTool, GenericShellTool # Import GenericShellTool

logger = logging.getLogger(__name__)

class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}
        # Store metadata for discovered tools to enable proper re-creation
        self._discovered_tool_metadata: Dict[str, str] = {} # tool_name -> executable_path
        self._load_tools()
        # NmapTool, SubfinderTool, HttpxTool, NucleiTool will now register themselves
        # in their respective modules to avoid circular imports.
        # The registry.load_registry() call at the end of this file will handle
        # restoring previously discovered tools after built-in tools register.

    def _load_tools(self):
        """Load tools from actual installed locations"""
        # Register built-in tools that do not self-register from their own files
        self._tools["shell"] = ShellTool()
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
                        # Avoid adding built-in tools again as generic ones
                        if item in self._tools:
                            continue

                        # Check if it's a known security tool
                        if self._is_security_tool(item):
                            logger.info(f"Discovered security tool: {item} at {full_path}")
                            tool_instance = GenericShellTool(tool_name=item, executable_path=full_path)
                            tool_instance.category = "Discovered"
                            self._tools[item] = tool_instance
                            self._discovered_tool_metadata[item] = full_path

    def _is_security_tool(self, name: str) -> bool:
        """Check if a tool name matches known security tools"""
        security_keywords = [
            "nmap", "subfinder", "nuclei", "sqlmap", "metasploit",
            "hydra", "nikto", "masscan", "whatweb", "sslscan",
            "commix", "dirb", "gobuster", "wfuzz", "burp",
            "bettercap", "aircrack", "wireshark", "tcpdump", # Added 'wireshark', 'tcpdump' for completeness
            "ffuf", "enum4linux", "smbclient", "rpcclient", "john", "hashcat",
            "searchsploit", "exploitdb", "msfconsole"
        ]
        return any(keyword in name.lower() for keyword in security_keywords)

    def _create_tool_instance(self, name: str, path: str) -> BaseTool:
        """
        Creates a tool instance for a discovered tool.
        This method is now simplified to directly use GenericShellTool.
        In a more advanced setup, this could attempt to load Python classes first.
        """
        # Removed dynamic class creation. Now directly uses GenericShellTool.
        logger.info(f"Registering '{name}' as a GenericShellTool from path '{path}'.")
        return GenericShellTool(tool_name=name, executable_path=path)

    def get(self, tool_name: str) -> BaseTool:
        """Get a tool by name"""
        return self._tools.get(tool_name)

    def register_tool(self, tool_instance: BaseTool):
        """Register a tool instance with the registry."""
        if tool_instance.get_name() in self._tools:
            logger.warning(f"Tool '{tool_instance.get_name()}' is already registered. Overwriting.")
        self._tools[tool_instance.get_name()] = tool_instance
        logger.info(f"Registered tool: {tool_instance.get_name()}")


    def list_tools(self) -> List[str]:
        """Returns a list of all registered tool names."""
        return list(self._tools.keys())

    def save_registry(self):
        """Save the registry state to a JSON file"""
        # Store both built-in and discovered tools metadata
        registry_data = {
            "built_in_tools": [name for name in self._tools.keys() if name not in self._discovered_tool_metadata], # Get names of built-in tools
            "discovered_tools": self._discovered_tool_metadata # Store metadata for discovered tools
        }
        try:
            with open(os.path.expanduser("~/.apex_sentinel/tools_registry.json"), "w") as f:
                json.dump(registry_data, f, indent=2)
            logger.info("Tool registry saved successfully.")
        except Exception as e:
            logger.error(f"Failed to save tool registry: {e}")

    def load_registry(self):
        """Load the registry state from a JSON file"""
        # Import tools here to avoid circular dependency at top level
        try:
            from .web.subfinder import SubfinderTool
            from .web.httpx import HttpxTool
            from .web.nuclei import NucleiTool
            from .network.nmap import NmapTool
            
            # Manually register built-ins if they don't self-register
            if "subfinder" not in self._tools: self.register_tool(SubfinderTool())
            if "httpx" not in self._tools: self.register_tool(HttpxTool())
            if "nuclei" not in self._tools: self.register_tool(NucleiTool())
            if "nmap" not in self._tools: self.register_tool(NmapTool())

            registry_file_path = os.path.expanduser("~/.apex_sentinel/tools_registry.json")
            if not os.path.exists(registry_file_path):
                logger.info("No existing tool registry file found.")
                return

            with open(registry_file_path, "r") as f:
                registry_data = json.load(f)
                
                # Load discovered tools
                for tool_name, executable_path in registry_data.get("discovered_tools", {}).items():
                    if tool_name not in self._tools: # Only add if not already registered
                        logger.info(f"Loading discovered tool '{tool_name}' from registry.")
                        self._tools[tool_name] = self._create_tool_instance(tool_name, executable_path)
                        self._discovered_tool_metadata[tool_name] = executable_path

                logger.info(f"Loaded registry with {len(self._tools)} tools in total.")
        except FileNotFoundError:
            logger.info("No existing registry found.")
        except json.JSONDecodeError as e:
            logger.error(f"Error loading registry: {e}")
        except Exception as e:
            logger.error(f"An unexpected error occurred during registry loading: {e}")

# Create and export a global registry instance
registry = ToolRegistry()
registry.load_registry()
