import os
import asyncio
import logging
import json
import shutil
import time
from pathlib import Path
from typing import Dict, Any, Optional, AsyncGenerator

from apex_sentinel.core.config import settings
from apex_sentinel.tools.shell import ShellTool

logger = logging.getLogger(__name__)

class ToolInstaller:
    def __init__(self, shell: ShellTool, ai_service=None):
        self.shell = shell
        self.ai_service = ai_service
        self.tools_dir = settings.data_dir / "tools"
        self.tools_dir.mkdir(parents=True, exist_ok=True)
        self.registry_file = settings.data_dir / "tools_registry.json"
        self._ensure_registry()

    def _ensure_registry(self):
        if not self.registry_file.exists():
            self.registry_file.write_text("{}")
        
        try:
            registry = self.get_installed_tools()
        except:
            registry = {}
            
        defaults_added = False
        
        # Helper to get current time safely
        now = str(time.time())
        wordlists_dir = str(settings.data_dir / "wordlists")
        results_dir = str(settings.results_dir)
        Path(wordlists_dir).mkdir(parents=True, exist_ok=True)

        default_tools = {
            "nmap": {
                "name": "nmap",
                "executable": settings.nmap_path,
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "Network exploration tool and security / port scanner",
                "arguments": [
                    {"flag": "-sV", "type": "bool", "label": "Service Version", "desc": "Probe open ports to determine service/version info", "default": True},
                    {"flag": "-sC", "type": "bool", "label": "Default Scripts", "desc": "Equivalent to --script=default", "default": True},
                    {"flag": "-O", "type": "bool", "label": "OS Detection", "desc": "Enable OS detection", "default": False},
                    {"flag": "-p", "type": "string", "label": "Port Range", "desc": "e.g. 1-65535, -, 80,443", "default": "-"},
                    {"flag": "-T", "type": "select", "label": "Timing Template", "options": ["0", "1", "2", "3", "4", "5"], "default": "4"},
                    {"flag": "-oN", "type": "file_out", "label": "Output File", "desc": "Save normal output to file", "default": f"{results_dir}/nmap_scan.txt"}
                ]
            },
            "nuclei": {
                "name": "nuclei",
                "executable": settings.nuclei_path,
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "Fast and customizable vulnerability scanner based on templates",
                "arguments": [
                    {"flag": "-t", "type": "path", "label": "Templates", "desc": "Path to template directory", "default": settings.nuclei_templates_path},
                    {"flag": "-s", "type": "select", "label": "Severity", "options": ["critical", "high", "medium", "low", "info"], "desc": "Filter by severity"},
                    {"flag": "-json", "type": "bool", "label": "JSON Output", "desc": "Write output in JSON format", "default": True}
                ]
            },
            "metasploit": {
                "name": "metasploit",
                "executable": "msfconsole",
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "Penetration testing framework",
                "arguments": [
                    {"flag": "-q", "type": "bool", "label": "Quiet", "default": True},
                    {"flag": "-x", "type": "string", "label": "Execute Command", "desc": "Execute string as console commands"}
                ]
            },
            "subfinder": {
                "name": "subfinder",
                "executable": "subfinder",
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "Subdomain discovery tool",
                "arguments": [
                    {"flag": "-d", "type": "target", "label": "Domain", "desc": "Target domain"},
                    {"flag": "-silent", "type": "bool", "label": "Silent", "default": True},
                    {"flag": "-o", "type": "file_out", "label": "Output", "default": f"{results_dir}/subdomains.txt"}
                ]
            },
            "httpx": {
                "name": "httpx",
                "executable": "httpx",
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "Fast and multi-purpose HTTP toolkit",
                "arguments": [
                    {"flag": "-sc", "type": "bool", "label": "Status Code", "default": True},
                    {"flag": "-title", "type": "bool", "label": "Title", "default": True},
                    {"flag": "-tech-detect", "type": "bool", "label": "Tech Detect", "default": True}
                ]
            },
            "dnsenum": {
                "name": "dnsenum",
                "executable": "dnsenum",
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "DNS enumeration tool",
                "arguments": [
                    {"flag": "--enum", "type": "bool", "label": "Enumerate", "default": True},
                    {"flag": "--noreverse", "type": "bool", "label": "No Reverse", "default": True},
                    {"flag": "", "type": "target", "label": "Domain", "position": "end"}
                ]
            },
            "whois": {
                "name": "whois",
                "executable": "whois",
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "Domain registration information",
                "arguments": [
                    {"flag": "", "type": "target", "label": "Domain", "position": "end"}
                ]
            },
            "sslscan": {
                "name": "sslscan",
                "executable": "sslscan",
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "SSL/TLS configuration scanner",
                "arguments": [
                    {"flag": "--no-failed", "type": "bool", "label": "Hide Failed", "default": True},
                    {"flag": "", "type": "target", "label": "Target", "position": "end"}
                ]
            },
            "whatweb": {
                "name": "whatweb",
                "executable": "whatweb",
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "Next generation web scanner",
                "arguments": [
                    {"flag": "-a", "type": "select", "label": "Aggression Level", "options": ["1", "3", "4"], "default": "3"},
                    {"flag": "", "type": "target", "label": "URL", "position": "end"}
                ]
            },
            "nikto": {
                "name": "nikto",
                "executable": "nikto",
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "Web server scanner",
                "arguments": [
                    {"flag": "-h", "type": "target", "label": "Host"},
                    {"flag": "-Tuning", "type": "string", "label": "Tuning", "default": "x", "desc": "Scan tuning (x = reverse tuning)"}
                ]
            },
            "sqlmap": {
                "name": "sqlmap",
                "executable": "sqlmap",
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "Automatic SQL injection and database takeover tool",
                "arguments": [
                    {"flag": "-u", "type": "target", "label": "URL", "desc": "Target URL"},
                    {"flag": "--batch", "type": "bool", "label": "Batch Mode", "desc": "Never ask for user input", "default": True},
                    {"flag": "--dbs", "type": "bool", "label": "Enumerate DBs", "desc": "Enumerate DBMS databases", "default": False},
                    {"flag": "--level", "type": "select", "label": "Level", "options": ["1", "2", "3", "4", "5"], "default": "1"},
                    {"flag": "--risk", "type": "select", "label": "Risk", "options": ["1", "2", "3"], "default": "1"}
                ]
            },
            "hydra": {
                "name": "hydra",
                "executable": "hydra",
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "Parallelized login cracker",
                "arguments": [
                    {"flag": "-l", "type": "string", "label": "Login", "desc": "Single login name"},
                    {"flag": "-P", "type": "file_in", "label": "Password List", "desc": "Path to password wordlist", "default": f"{wordlists_dir}/passwords.txt"},
                    {"flag": "service", "type": "string", "label": "Service", "desc": "ssh, ftp, http-post-form, etc", "position": "end"},
                    {"flag": "target", "type": "target", "label": "Target IP", "position": "end"}
                ]
            },
            "john": {
                "name": "john",
                "executable": "john",
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "John the Ripper password cracker",
                "arguments": [
                    {"flag": "--wordlist", "type": "file_in", "label": "Wordlist", "default": f"{wordlists_dir}/passwords.txt"},
                    {"flag": "--format", "type": "string", "label": "Format", "desc": "Hash format (e.g., raw-md5)"},
                    {"flag": "", "type": "file_in", "label": "Hash File", "position": "end"}
                ]
            },
            "hashcat": {
                "name": "hashcat",
                "executable": "hashcat",
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "Advanced password recovery",
                "arguments": [
                    {"flag": "-m", "type": "string", "label": "Hash Type", "default": "0", "desc": "0 = MD5, 100 = SHA1, etc."},
                    {"flag": "-a", "type": "select", "label": "Attack Mode", "options": ["0", "3"], "default": "0", "desc": "0 = Straight, 3 = Brute-force"},
                    {"flag": "", "type": "file_in", "label": "Hash File", "position": "end"}
                ]
            },
            "bettercap": {
                "name": "bettercap",
                "executable": "bettercap",
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "The Swiss Army knife for 802.11, BLE, IPv4 and IPv6 networks reconnaissance and MITM attacks",
                "arguments": [
                    {"flag": "-iface", "type": "string", "label": "Interface", "default": "eth0"},
                    {"flag": "-eval", "type": "string", "label": "Startup Commands", "desc": "e.g. net.probe on; ticker on"}
                ]
            },
            "masscan": {
                "name": "masscan",
                "executable": "masscan",
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "Mass IP port scanner",
                "arguments": [
                    {"flag": "-p", "type": "string", "label": "Ports", "default": "0-65535"},
                    {"flag": "--rate", "type": "string", "label": "Rate", "default": "1000"},
                    {"flag": "", "type": "target", "label": "Target IP/Range", "position": "end"}
                ]
            },
            "skipfish": {
                "name": "skipfish",
                "executable": "skipfish",
                "source": "System/Pre-installed",
                "installed_at": now,
                "description": "Web application security reconnaissance tool",
                "arguments": [
                    {"flag": "-o", "type": "file_out", "label": "Output Dir", "default": f"{results_dir}/skipfish_out"},
                    {"flag": "", "type": "target", "label": "URL", "position": "end"}
                ]
            }
        }

        for name, meta in default_tools.items():
            # Check if actually available on system
            exe_path = meta["executable"].split()[0]
            is_available = False
            
            # 1. Check system PATH
            if shutil.which(exe_path):
                is_available = True
            
            # 2. Check Apex Tools Dir & Common Paths (fallback)
            if not is_available:
                home = Path.home()
                possible_paths = [
                    self.tools_dir / name / name,
                    self.tools_dir / name,
                    home / "go" / "bin" / name,
                    home / ".local" / "bin" / name
                ]
                
                for p in possible_paths:
                    if p.exists() and os.access(p, os.X_OK):
                        meta["executable"] = str(p) # Update to absolute path
                        is_available = True
                        break

            # Update status
            meta['status'] = 'installed' if is_available else 'missing'
            
            # Always add to registry so UI has definition, but mark status
            if name not in registry:
                registry[name] = meta
                defaults_added = True
            elif registry[name].get('status') != meta['status']:
                # Update status if changed
                registry[name]['status'] = meta['status']
                # If we found a path and the registry didn't have it (or had default), update it
                if is_available and registry[name].get('executable') != meta['executable']:
                    registry[name]['executable'] = meta['executable']
                defaults_added = True
        
        if defaults_added:
            self.registry_file.write_text(json.dumps(registry, indent=2))

    def get_installed_tools(self) -> Dict[str, Any]:
        try:
            return json.loads(self.registry_file.read_text())
        except:
            return {}

    def _save_tool(self, name: str, metadata: Dict):
        registry = self.get_installed_tools()
        registry[name] = metadata
        self.registry_file.write_text(json.dumps(registry, indent=2))

    async def install_tool(self, name: str) -> AsyncGenerator[Dict[str, Any], None]:
        """Generic entry point for tool installation."""
        yield {"type": "log", "level": "INFO", "message": f"Starting installation for {name}..."}
        
        if name == "ffuf":
            async for msg in self._install_go_tool("github.com/ffuf/ffuf/v2@latest", "ffuf"): yield msg
        elif name == "wpscan":
            async for msg in self._install_gem_tool("wpscan"): yield msg
        elif name == "commix":
            async for msg in self._install_git_tool("https://github.com/commixproject/commix.git", "commix"): yield msg
        elif name == "responder":
            async for msg in self._install_git_tool("https://github.com/lgandx/Responder.git", "responder"): yield msg
        elif name == "spray":
            async for msg in self._install_git_tool("https://github.com/SpiderLabs/Spray.git", "spray"): yield msg
        elif name in ["whatweb", "tcpdump", "tshark", "aircrack-ng", "crunch"]:
            async for msg in self._install_apt_tool(name): yield msg
        elif name == "searchsploit":
            async for msg in self._install_apt_tool("exploitdb"): yield msg
        elif name.startswith("impacket"):
            async for msg in self._install_pip_tool("impacket"): yield msg
        elif name == "msfvenom":
            async for msg in self._install_apt_tool("metasploit-framework"): yield msg
        elif name == "burpsuite":
            async for msg in self._install_apt_tool("burpsuite"): yield msg
        else:
            yield {"type": "log", "level": "ERROR", "message": f"No recipe for {name}. Try manual install."}

    async def _install_pip_tool(self, package: str):
        yield {"type": "log", "level": "INFO", "message": f"Running: pip install {package}"}
        res = await self.shell.execute(f"pip install {package}")
        
        if res["returncode"] == 0:
            yield {"type": "log", "level": "SUCCESS", "message": f"{package} installed successfully."}
        else:
            yield {"type": "log", "level": "ERROR", "message": f"Install failed: {res['stderr']}"}

    async def _install_go_tool(self, package: str, binary_name: str):
        if not shutil.which("go"):
            yield {"type": "log", "level": "ERROR", "message": "Go is not installed."}
            return

        yield {"type": "log", "level": "INFO", "message": f"Running: go install {package}"}
        res = await self.shell.execute(f"go install {package}")
        
        if res["returncode"] == 0:
            yield {"type": "log", "level": "SUCCESS", "message": f"{binary_name} installed successfully."}
            # Ensure it's in path or symlinked
            home = Path.home()
            go_bin = home / "go/bin" / binary_name
            if go_bin.exists():
                yield {"type": "log", "level": "INFO", "message": f"Binary located at {go_bin}"}
        else:
            yield {"type": "log", "level": "ERROR", "message": f"Install failed: {res['stderr']}"}

    async def _install_gem_tool(self, package: str):
        if not shutil.which("gem"):
            yield {"type": "log", "level": "ERROR", "message": "Ruby/Gem is not installed."}
            return

        yield {"type": "log", "level": "INFO", "message": f"Running: gem install {package}"}
        res = await self.shell.execute(f"gem install {package}")
        
        if res["returncode"] == 0:
            yield {"type": "log", "level": "SUCCESS", "message": f"{package} installed successfully."}
        else:
            yield {"type": "log", "level": "ERROR", "message": f"Install failed: {res['stderr']}"}

    async def _install_apt_tool(self, package: str):
        yield {"type": "log", "level": "INFO", "message": f"Attempting apt-get install {package} (requires sudo/root)"}
        res = await self.shell.execute(f"apt-get install -y {package}")
        if res["returncode"] == 0:
            yield {"type": "log", "level": "SUCCESS", "message": f"{package} installed."}
        else:
            yield {"type": "log", "level": "ERROR", "message": f"Apt failed: {res['stderr']}"}

    async def _install_git_tool(self, repo: str, name: str):
        target_dir = self.tools_dir / name
        if target_dir.exists():
            yield {"type": "log", "level": "INFO", "message": f"Removing existing directory {target_dir}"}
            shutil.rmtree(target_dir)
            
        yield {"type": "log", "level": "INFO", "message": f"Cloning {repo}..."}
        res = await self.shell.execute(f"git clone {repo} {target_dir}")
        
        if res["returncode"] == 0:
            yield {"type": "log", "level": "SUCCESS", "message": "Repo cloned."}
            # Check for requirements.txt
            if (target_dir / "requirements.txt").exists():
                yield {"type": "log", "level": "INFO", "message": "Installing Python requirements..."}
                await self.shell.execute(f"pip install -r {target_dir}/requirements.txt")
        else:
            yield {"type": "log", "level": "ERROR", "message": f"Clone failed: {res['stderr']}"}

    async def refresh_tool_arguments(self, tool_name: str) -> Dict[str, Any]:
        """
        Runs the tool's help command, parses it via AI, and updates the registry.
        """
        registry = self.get_installed_tools()
        if tool_name not in registry:
            raise ValueError(f"Tool {tool_name} not found in registry")

        tool_meta = registry[tool_name]
        executable = tool_meta.get("executable", tool_name)

        # 1. Get Help Output
        # Try --help first, then -h
        logger.info(f"Fetching help output for {tool_name}...")
        res = await self.shell.execute(f"{executable} --help")
        if res['returncode'] != 0 or not res['stdout']:
            res = await self.shell.execute(f"{executable} -h")
        
        help_output = (res['stdout'] + res['stderr']).strip()
        
        if not help_output:
            raise Exception("Could not retrieve help output from tool.")

        # 2. AI Parsing
        if not self.ai_service:
            raise Exception("AI Service not configured. Cannot parse arguments.")

        prompt = (
            f"Parse the following help output for the tool '{tool_name}' into a JSON argument schema for a UI.\n"
            f"Help Output:\n{help_output[:4000]}\n\n" # Truncate to avoid token limits
            "Return a JSON List of objects with this schema:\n"
            "[{'flag': '-f', 'type': 'bool|string|file_in|file_out|target|select', 'label': 'Friendly Name', 'desc': 'Short description', 'default': 'value', 'options': ['a','b']}]\n"
            "Rules:\n"
            "1. 'bool' for flags that take no value.\n"
            "2. 'target' for the main target argument (IP/URL).\n"
            "3. 'file_in' for wordlists/inputs, 'file_out' for outputs.\n"
            "4. 'select' if specific options are listed.\n"
            "5. Limit to the 15 most useful arguments.\n"
            "6. Return JSON ONLY."
        )

        logger.info(f"Asking AI to parse arguments for {tool_name}...")
        ai_resp = await self.ai_service.get_response(prompt)
        
        # 3. Parse JSON
        try:
            json_str = ai_resp.strip()
            if "```json" in json_str:
                json_str = json_str.split("```json")[1].split("```")[0]
            elif "```" in json_str:
                json_str = json_str.split("```")[1].split("```")[0]
            
            new_args = json.loads(json_str)
            
            if isinstance(new_args, list):
                # Update Registry
                tool_meta['arguments'] = new_args
                tool_meta['help_output'] = help_output # Cache help
                self._save_tool(tool_name, tool_meta)
                return tool_meta
            else:
                raise ValueError("AI returned invalid format")
                
        except Exception as e:
            logger.error(f"Failed to parse AI response: {e}")
            raise Exception(f"Failed to parse arguments: {e}")

    async def install_from_github(self, url: str) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Full installation workflow: Clone -> Analyze -> Install -> Verify -> Register
        Yields log events.
        """
        def log(msg, level="INFO"):
            return {"type": "log", "level": level, "message": msg, "time": str(time.time())}

        try:
            # 1. Parse URL
            if not url.endswith(".git"):
                url += ".git"
            repo_name = url.split("/")[-1].replace(".git", "")
            install_path = self.tools_dir / repo_name
            
            yield log(f"Starting installation of {repo_name} from {url}...")
            yield log(f"Install path: {install_path}")

            # 2. Clone
            if install_path.exists():
                yield log(f"Directory {install_path} exists. Removing...")
                try:
                    shutil.rmtree(install_path)
                except Exception as e:
                    yield log(f"Failed to remove existing directory: {e}", "ERROR")
                    return
            
            yield log(f"Cloning repository...")
            # Use longer timeout for cloning
            res = await self.shell.execute(f"git clone {url} {install_path}", timeout=300)
            
            if res['returncode'] != 0:
                yield log(f"Clone failed: {res['stderr']}", "ERROR")
                # Check if git is installed
                git_check = await self.shell.execute("git --version")
                if git_check['returncode'] != 0:
                     yield log("CRITICAL: 'git' command not found. Please install git.", "ERROR")
                return
            
            yield log(f"Clone successful. Analyzing...")

            # 3. Analyze Repository
            yield log("Analyzing repository structure...")
            
            # List files to help analysis
            ls_res = await self.shell.execute(f"ls -R {install_path}")
            file_structure = ls_res.get('stdout', '')[:2000] # Truncate for AI context
            
            # Read README if exists
            readme_content = ""
            readme_path = install_path / "README.md"
            if readme_path.exists():
                readme_content = readme_path.read_text()[:3000] # Truncate
            
            # 4. AI Determination of Install Method
            install_cmds = []
            usage_hint = ""
            executable = ""
            help_cmd = ""
            arguments = []
            
            if self.ai_service:
                yield log("Consulting AI for installation strategy and argument schema...")
                prompt = (
                    f"I am installing a tool from {url}.\n"
                    f"Help Output/README excerpt:\n{readme_content}\n\n"
                    "1. Determine installation commands.\n"
                    "2. Create a JSON schema for the tool's arguments to build a UI.\n"
                    "Schema format: [{'flag': '-f', 'type': 'bool|string|file_in|file_out|target', 'label': 'Friendly Name', 'default': 'val', 'desc': 'Tooltip'}]\n"
                    "Return JSON ONLY: {'install_commands': [], 'executable_path': '', 'help_command': '', 'arguments': []}"
                )
                ai_resp = await self.ai_service.get_response(prompt)
                try:
                    # Clean AI response
                    json_str = ai_resp.strip()
                    if "```json" in json_str:
                        json_str = json_str.split("```json")[1].split("```")[0]
                    elif "```" in json_str:
                        json_str = json_str.split("```")[1].split("```")[0]
                    
                    plan = json.loads(json_str)
                    install_cmds = plan.get('install_commands', [])
                    executable = plan.get('executable_path', repo_name)
                    help_cmd = plan.get('help_command', f"{executable} --help")
                    arguments = plan.get('arguments', [])
                except Exception as e:
                    yield log(f"AI Analysis failed parsing: {e}. Falling back to heuristics.", "WARNING")
                    # Fallback heuristics
                    if (install_path / "pyproject.toml").exists():
                        yield log("Detected pyproject.toml. Attempting install...", "INFO")
                        if shutil.which("uv"):
                            install_cmds = [f"cd {install_path} && uv sync"]
                            # Try to find the script name from the repo name
                            # For dnsrecon, the script is dnsrecon.py
                            script_name = f"{repo_name}.py"
                            if (install_path / script_name).exists():
                                executable = f"cd {install_path} && uv run {script_name}"
                            else:
                                executable = f"cd {install_path} && uv run {repo_name}"
                            
                            help_cmd = f"{executable} --help"
                        else:
                            install_cmds = [f"pip install {install_path}"]
                            executable = repo_name
                            help_cmd = f"{executable} --help"
                    elif (install_path / "requirements.txt").exists():
                        install_cmds = [f"pip install -r {install_path}/requirements.txt"]
                        executable = "python3 " + str(install_path / f"{repo_name}.py")
                        help_cmd = f"{executable} --help"
                    elif (install_path / "setup.py").exists():
                        install_cmds = [f"pip install {install_path}"]
                        executable = repo_name
                        help_cmd = f"{executable} --help"
                    elif (install_path / "go.mod").exists():
                        install_cmds = [f"cd {install_path} && go build ."]
                        executable = str(install_path / repo_name)
                        help_cmd = f"{executable} -h"
                    elif (install_path / "Makefile").exists():
                        install_cmds = [f"cd {install_path} && make"]
                        executable = str(install_path / repo_name)
                        help_cmd = f"{executable} --help"
                    else:
                        executable = str(install_path / repo_name)
                        help_cmd = f"{executable} --help"

            # 5. Execute Installation
            for cmd in install_cmds:
                yield log(f"Executing: {cmd}")
                # Ensure we run in the right context if cd is involved, but shell tool handles cwd statefully if separate commands
                # For safety, we prepend cd if the command implies relative path
                if cmd.startswith("pip") or cmd.startswith("go") or cmd.startswith("make") or cmd.startswith("./"):
                     # Best effort execution
                     pass
                
                res = await self.shell.execute(cmd)

                # Retry with sudo if permission denied
                if res['returncode'] != 0:
                    err = res['stderr'].lower()
                    if "permission denied" in err or "root" in err or "eacces" in err:
                        yield log(f"Permission denied. Retrying with sudo...", "WARNING")
                        res = await self.shell.execute_sudo(cmd)

                if res['returncode'] != 0:
                    yield log(f"Command failed: {res['stderr']}", "WARNING")
                else:
                    yield log(res['stdout'])

            # 6. Verify & Get Help
            yield log(f"Verifying installation with: {help_cmd}")
            res = await self.shell.execute(help_cmd)
            
            if res['returncode'] != 0 and "usage" not in res['stderr'].lower():
                yield log(f"Verification failed. Tool might not be in PATH or failed to build.", "ERROR")
                return
            
            help_output = res['stdout'] + res['stderr']
            yield log("Tool verified successfully.")

            # 7. Register
            metadata = {
                "name": repo_name,
                "path": str(install_path),
                "executable": executable,
                "help_output": help_output,
                "installed_at": str(time.time()),
                "source": url,
                "arguments": arguments
            }
            self._save_tool(repo_name, metadata)
            
            yield log(f"Tool '{repo_name}' registered and ready for use.", "SUCCESS")
            yield {"type": "status", "status": "completed", "result": "success"}

        except Exception as e:
            yield log(f"Installation error: {str(e)}", "ERROR")
            yield {"type": "status", "status": "failed", "result": "error"}
