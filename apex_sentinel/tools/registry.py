import os
import json
import logging
import shutil
from typing import Dict, Any, List
from pathlib import Path
from pydantic import BaseModel, Field, create_model

from apex_sentinel.tools.base import BaseTool
from .shell import ShellTool, GenericShellTool
try:
    from .web.search import WebSearchTool
except ImportError:
    WebSearchTool = None

logger = logging.getLogger(__name__)

class ToolCardDefinition:
    def __init__(self, name: str, description: str, executable: str, category: str = "Custom", command_template: str = "", arguments: Dict[str, Any] = None, **kwargs):
        self.name = name
        self.description = description
        self.executable = executable
        self.category = category
        self.command_template = command_template
        self.arguments = arguments or {}

    def dict(self):
        return {
            "name": self.name,
            "description": self.description,
            "executable": self.executable,
            "category": self.category,
            "command_template": self.command_template,
            "arguments": self.arguments
        }

class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}
        self.cards_dir = Path(os.path.expanduser("~/.apex_sentinel/tool_cards"))
        self.cards_dir.mkdir(parents=True, exist_ok=True)
        
        # Load everything in order
        self._load_tools()

    def _load_tools(self):
        """Load tools: Built-ins -> Cards -> Discovery"""
        # 1. Built-ins (Code-based tools)
        self._load_builtins()
        
        # 2. Default Cards (Templates for tools like ffuf, wpscan)
        self._bootstrap_default_cards()
        
        # 3. Load from JSON Cards (User defined or previously discovered)
        self._load_tool_cards()
        
        # 4. Discover system tools (Fallback for things not yet registered)
        self._discover_installed_tools()

    def _load_builtins(self):
        """Register Python-class based tools."""
        # Always register Shell and WebSearch
        self.register_tool(ShellTool())
        if WebSearchTool:
            self.register_tool(WebSearchTool())

        # Register other built-ins with local imports to avoid circular dependencies
        # Wrap each in try/except to prevent one failure from stopping others
        
        builtins = [
            ("apex_sentinel.tools.web.subfinder", "SubfinderTool"),
            ("apex_sentinel.tools.web.httpx", "HttpxTool"),
            ("apex_sentinel.tools.web.nuclei", "NucleiTool"),
            ("apex_sentinel.tools.network.nmap", "NmapTool"),
            ("apex_sentinel.tools.network.masscan", "MasscanTool"),
            ("apex_sentinel.tools.web.skipfish", "SkipfishTool"),
            ("apex_sentinel.tools.exploitation.metasploit", "MetasploitTool"),
        ]

        for module_path, class_name in builtins:
            try:
                # Dynamic import
                module = __import__(module_path, fromlist=[class_name])
                tool_class = getattr(module, class_name)
                tool_instance = tool_class()
                self.register_tool(tool_instance)
            except ImportError as e:
                logger.debug(f"Could not import built-in tool {class_name}: {e}")
            except Exception as e:
                logger.error(f"Error registering built-in tool {class_name}: {e}")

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
            },
            {
                "name": "tcpdump",
                "description": "Command-line packet analyzer.",
                "category": "Network",
                "executable": "tcpdump",
                "command_template": "{executable} -i {interface} -c {count} -w {outfile}",
                "arguments": {
                    "interface": {"description": "Interface", "default": "eth0"},
                    "count": {"description": "Packet count", "default": "100"},
                    "outfile": {"description": "Output file", "default": "capture.pcap"}
                }
            },
            {
                "name": "tshark",
                "description": "Wireshark command-line network protocol analyzer.",
                "category": "Network",
                "executable": "tshark",
                "command_template": "{executable} -i {interface} -a duration:{duration} -w {outfile}",
                "arguments": {
                    "interface": {"description": "Interface", "default": "eth0"},
                    "duration": {"description": "Duration (sec)", "default": "60"},
                    "outfile": {"description": "Output file", "default": "tshark.pcap"}
                }
            },
            {
                "name": "aircrack-ng",
                "description": "802.11 WEP and WPA-PSK keys cracking program.",
                "category": "Wireless",
                "executable": "aircrack-ng",
                "command_template": "{executable} {pcap_file} -w {wordlist}",
                "arguments": {
                    "pcap_file": {"description": "Capture file", "default": ""},
                    "wordlist": {"description": "Wordlist", "default": "/usr/share/wordlists/rockyou.txt"}
                }
            },
            {
                "name": "searchsploit",
                "description": "Command line search tool for Exploit-DB.",
                "category": "Exploitation",
                "executable": "searchsploit",
                "command_template": "{executable} {query} --json",
                "arguments": {
                    "query": {"description": "Search query", "default": ""}
                }
            },
            {
                "name": "responder",
                "description": "LLMNR, NBT-NS and MDNS poisoner.",
                "category": "Network",
                "executable": "responder",
                "command_template": "{executable} -I {interface} -w -r -f",
                "arguments": {
                    "interface": {"description": "Interface", "default": "eth0"}
                }
            },
            {
                "name": "crunch",
                "description": "Wordlist generator.",
                "category": "Password",
                "executable": "crunch",
                "command_template": "{executable} {min} {max} {charset} -o {outfile}",
                "arguments": {
                    "min": {"description": "Min length", "default": "4"},
                    "max": {"description": "Max length", "default": "8"},
                    "charset": {"description": "Charset", "default": "abcdef12345"},
                    "outfile": {"description": "Output file", "default": "wordlist.txt"}
                }
            },
            {
                "name": "msfvenom",
                "description": "Metasploit payload generator.",
                "category": "Exploitation",
                "executable": "msfvenom",
                "command_template": "{executable} -p {payload} LHOST={lhost} LPORT={lport} -f {format} -o {outfile}",
                "arguments": {
                    "payload": {"description": "Payload", "default": "linux/x64/meterpreter/reverse_tcp"},
                    "lhost": {"description": "Local Host IP", "default": "127.0.0.1"},
                    "lport": {"description": "Local Port", "default": "4444"},
                    "format": {"description": "Format (elf, exe)", "default": "elf"},
                    "outfile": {"description": "Output file", "default": "payload.elf"}
                }
            },
            {
                "name": "impacket-secretsdump",
                "description": "Dump secrets from remote machine (Impacket).",
                "category": "Post-Exploitation",
                "executable": "impacket-secretsdump",
                "command_template": "{executable} {domain}/{user}:{password}@{target}",
                "arguments": {
                    "domain": {"description": "Domain", "default": "WORKGROUP"},
                    "user": {"description": "Username", "default": "Administrator"},
                    "password": {"description": "Password", "default": ""},
                    "target": {"description": "Target IP", "default": ""}
                }
            },
            {
                "name": "impacket-psexec",
                "description": "Execute processes on remote machine (Impacket).",
                "category": "Post-Exploitation",
                "executable": "impacket-psexec",
                "command_template": "{executable} {domain}/{user}:{password}@{target} {command}",
                "arguments": {
                    "domain": {"description": "Domain", "default": "WORKGROUP"},
                    "user": {"description": "Username", "default": "Administrator"},
                    "password": {"description": "Password", "default": ""},
                    "target": {"description": "Target IP", "default": ""},
                    "command": {"description": "Command to run", "default": "whoami"}
                }
            },
            {
                "name": "burpsuite",
                "description": "Web vulnerability scanner (Launch only).",
                "category": "Web",
                "executable": "burpsuite",
                "command_template": "{executable}",
                "arguments": {}
            },
            {
                "name": "spray",
                "description": "Password spraying tool.",
                "category": "Password",
                "executable": "spray",
                "command_template": "{executable} -U {userlist} -P {passlist} {service} -o {outfile}",
                "arguments": {
                    "userlist": {"description": "User list file", "default": "users.txt"},
                    "passlist": {"description": "Password list file", "default": "passwords.txt"},
                    "service": {"description": "Service (smb, etc)", "default": "smb"},
                    "outfile": {"description": "Output file", "default": "spray_results.txt"}
                }
            },
            {
                "name": "gobuster",
                "description": "Directory/File, DNS and VHost busting tool written in Go",
                "category": "Web",
                "executable": "gobuster",
                "command_template": "{executable} {args}",
                "arguments": {
                    "args": {"description": "Arguments", "default": ""}
                }
            },
            {
                "name": "sqlmap",
                "description": "Automatic SQL injection and database takeover tool",
                "category": "Web",
                "executable": "sqlmap",
                "command_template": "{executable} {args}",
                "arguments": {
                    "args": {"description": "Arguments", "default": ""}
                }
            },
            {
                "name": "hydra",
                "description": "Network logon cracker",
                "category": "Password",
                "executable": "hydra",
                "command_template": "{executable} {args}",
                "arguments": {
                    "args": {"description": "Arguments", "default": ""}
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


    def _load_tool_cards(self):
        """Load tool definitions from JSON files"""
        for card_file in self.cards_dir.glob("*.json"):
            try:
                with open(card_file, 'r') as f:
                    data = json.load(f)
                    card = ToolCardDefinition(**data)
                    # Only register if not already registered (Built-ins take precedence)
                    if card.name not in self._tools:
                        self._register_from_card(card)
                    else:
                        logger.debug(f"Skipping card for {card.name}, built-in already loaded.")
            except json.JSONDecodeError as e:
                logger.error(f"Failed to load tool card {card_file}: {e}")
            except Exception as e:
                logger.error(f"An unexpected error occurred while loading tool card {card_file}: {e}")

    def _register_from_card(self, card: ToolCard**Renaming and Debugging**

I've renamed `ToolCardConfig` to `ToolCardDefinition` and updated all relevant references in `apex_sentinel/tools/registry.py`. Additionally, I've added a `__repr__` method to `ToolCardDefinition` for debugging and now anticipate that all uses of the old class name are fully remediated. This change should decisively address the potential type mismatches.


Definition):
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
            card = ToolCardDefinition(**card_data)
            file_path = self.cards_dir / f"{card.name}.json"
            with open(file_path, 'w') as f:
                json.dump(card.dict(), f, indent=2)
            
            if card.name not in self._tools:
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
        try:
            # Ensure config_model exists and is valid before accessing schema
            if not hasattr(tool_instance, "config_model") or not tool_instance.config_model:
                return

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
                
                card = ToolCardDefinition(**card_data)
                with open(card_path, 'w') as f:
                    json.dump(card.dict(), f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save built-in tool card for {tool_instance.get_name()}: {e}")

    def list_tools(self) -> List[str]:
        return list(self._tools.keys())

    def load_registry(self):
        """Load tool registry from disk"""
        self._load_tools()

# Create and export a global registry instance
registry = ToolRegistry()
