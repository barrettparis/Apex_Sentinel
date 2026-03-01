import os
import json
import logging
import shutil
from typing import Dict, Any, List
from pathlib import Path
from pydantic import BaseModel, Field, create_model

from apex_sentinel.tools.base import BaseTool
from .shell import ShellTool, GenericShellTool
from .web.search import WebSearchTool

logger = logging.getLogger(__name__)

class ToolCard(BaseModel):
    name: str
    description: str
    category: str = "Custom"
    executable: str
    command_template: str = "" # e.g. "{executable} -u {target} {args}"
    arguments: Dict[str, Any] = {} # Schema for args

class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}
        self.cards_dir = Path(os.path.expanduser("~/.apex_sentinel/tool_cards"))
        self.cards_dir.mkdir(parents=True, exist_ok=True)
        self._bootstrap_default_cards()
        self._load_tools()

    def _bootstrap_default_cards(self):
        """Creates default tool cards if they don't exist."""
        defaults = [
            {
                "name": "ffuf",
                "description": "Fast web fuzzer written in Go.",
                "category": "Web",
                "executable": "ffuf",
                "command_template": "{executable} -u {target}/FUZZ -w {wordlist} -mc {status_codes} -json",
                "arguments": {
                    "target": {"description": "Target URL", "default": ""},
                    "wordlist": {"description": "Wordlist path", "default": "/usr/share/wordlists/dirb/common.txt"},
                    "status_codes": {"description": "Match codes", "default": "200,204,301,302,307,401,403"}
                }
            },
            {
                "name": "wpscan",
                "description": "WordPress security scanner.",
                "category": "CMS",
                "executable": "wpscan",
                "command_template": "{executable} --url {target} --format json --no-update --disable-tls-checks",
                "arguments": {
                    "target": {"description": "Target URL", "default": ""},
                    "token": {"description": "API Token (optional)", "default": ""}
                }
            },
            {
                "name": "whatweb",
                "description": "Next generation web scanner.",
                "category": "Recon",
                "executable": "whatweb",
                "command_template": "{executable} {target} --log-json - --color=never",
                "arguments": {
                    "target": {"description": "Target URL", "default": ""},
                    "aggression": {"description": "Aggression level (1, 3, 4)", "default": "1"}
                }
            },
            {
                "name": "commix",
                "description": "Automated All-in-One OS Command Injection and Exploitation Tool.",
                "category": "Exploitation",
                "executable": "commix",
                "command_template": "{executable} --url={target} --batch --disable-coloring",
                "arguments": {
                    "target": {"description": "Target URL", "default": ""},
                    "level": {"description": "Level of tests (1-3)", "default": "1"}
                }
            }
        ]

        for card_data in defaults:
            path = self.cards_dir / f"{card_data['name']}.json"
            if not path.exists():
                try:
                    with open(path, 'w') as f:
                        json.dump(card_data, f, indent=2)
                except Exception as e:
                    logger.error(f"Failed to bootstrap card {card_data['name']}: {e}")

    def _load_tools(self):
        """Load tools from built-ins and JSON cards"""
        # 1. Register built-in Shell
        self._tools["shell"] = ShellTool()
        
        # 2. Load from JSON Cards
        self._load_tool_cards()
        
        # 3. Discover system tools (legacy fallback)
        self._discover_installed_tools()

    def _load_tool_cards(self):
        """Load tool definitions from JSON files"""
        for card_file in self.cards_dir.glob("*.json"):
            try:
                with open(card_file, 'r') as f:
                    data = json.load(f)
                    card = ToolCard(**data)
                    self._register_from_card(card)
            except Exception as e:
                logger.error(f"Failed to load tool card {card_file}: {e}")

    def _register_from_card(self, card: ToolCard):
        """Create a GenericShellTool from a card"""
        # Create dynamic config model from arguments dict
        fields = {}
        for arg_name, arg_props in card.arguments.items():
            default = arg_props.get("default", ...)
            desc = arg_props.get("description", "")
            fields[arg_name] = (str, Field(default=default, description=desc))
        
        ConfigModel = create_model(f"{card.name}Config", **fields)

        tool = GenericShellTool(
            tool_name=card.name,
            executable_path=card.executable,
            config_model=ConfigModel
        )
        tool.category = card.category
        tool.__doc__ = card.description
        # Store template on the instance for the executor to use
        tool.command_template = card.command_template 
        
        self._tools[card.name] = tool
        logger.info(f"Loaded tool from card: {card.name}")

    def save_tool_card(self, card_data: Dict[str, Any]):
        """Save a new tool card"""
        try:
            card = ToolCard(**card_data)
            file_path = self.cards_dir / f"{card.name}.json"
            with open(file_path, 'w') as f:
                json.dump(card.dict(), f, indent=2)
            
            # Register immediately
            self._register_from_card(card)
            return True
        except Exception as e:
            logger.error(f"Failed to save tool card: {e}")
            return False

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
                        if item in self._tools: continue # Skip if already loaded via card/built-in

                        if self._is_security_tool(item):
                            # Auto-generate a basic card for discovered tools
                            card_data = {
                                "name": item,
                                "description": f"Auto-discovered {item}",
                                "category": "Discovered",
                                "executable": full_path,
                                "arguments": {"args": {"description": "Command line arguments", "default": ""}}
                            }
                            self.save_tool_card(card_data)

    def _is_security_tool(self, name: str) -> bool:
        """Check if a tool name matches known security tools"""
        security_keywords = [
            "nmap", "subfinder", "nuclei", "sqlmap", "metasploit",
            "hydra", "nikto", "masscan", "whatweb", "sslscan",
            "commix", "dirb", "gobuster", "wfuzz", "burp",
            "bettercap", "aircrack", "wireshark", "tcpdump",
            "ffuf", "enum4linux", "smbclient", "rpcclient", "john", "hashcat",
            "searchsploit", "exploitdb", "msfconsole"
        ]
        return any(keyword in name.lower() for keyword in security_keywords)

    def get(self, tool_name: str) -> BaseTool:
        return self._tools.get(tool_name)

    def is_installed(self, tool_name: str) -> bool:
        """Check if the tool's executable exists in path"""
        tool = self.get(tool_name)
        if not tool: return False
        
        exe = getattr(tool, "executable_path", tool_name)
        return shutil.which(exe) is not None or os.path.exists(exe)

    def register_tool(self, tool_instance: BaseTool):
        if tool_instance.get_name() in self._tools:
            logger.warning(f"Tool '{tool_instance.get_name()}' is already registered. Overwriting.")
        self._tools[tool_instance.get_name()] = tool_instance
        
        # Generate card for built-ins if missing
        card_path = self.cards_dir / f"{tool_instance.get_name()}.json"
        if not card_path.exists():
            # Infer args from config_model
            args = {}
            schema = tool_instance.config_model.model_json_schema()
            for prop, details in schema.get("properties", {}).items():
                args[prop] = {
                    "description": details.get("description", ""),
                    "default": details.get("default", "")
                }
            
            card_data = {
                "name": tool_instance.get_name(),
                "description": tool_instance.__doc__ or "Built-in tool",
                "category": getattr(tool_instance, "category", "Built-in"),
                "executable": getattr(tool_instance, "executable_path", tool_instance.get_name()),
                "arguments": args
            }
            self.save_tool_card(card_data)

    def list_tools(self) -> List[str]:
        return list(self._tools.keys())

    def load_registry(self):
        """Load the registry state"""
        # Import tools here to avoid circular dependency
        try:
            from .web.subfinder import SubfinderTool
            from .web.httpx import HttpxTool
            from .web.nuclei import NucleiTool
            from .network.nmap import NmapTool
            
            # Register built-ins
            if "subfinder" not in self._tools: self.register_tool(SubfinderTool())
            if "httpx" not in self._tools: self.register_tool(HttpxTool())
            if "nuclei" not in self._tools: self.register_tool(NucleiTool())
            if "nmap" not in self._tools: self.register_tool(NmapTool())
            if "web_search" not in self._tools: self.register_tool(WebSearchTool())

        except Exception as e:
            logger.error(f"Error loading built-in tools: {e}")

# Create and export a global registry instance
registry = ToolRegistry()
registry.load_registry()
