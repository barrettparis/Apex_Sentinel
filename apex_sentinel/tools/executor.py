import logging
import re
import os
import json
from typing import Any, Dict, List, Optional

from apex_sentinel.tools.registry import registry

logger = logging.getLogger(__name__)


class ToolExecutor:
    """
    Convenience wrapper around the tool registry with light parsing helpers.

    Agents call this instead of reaching into the registry directly.
    """

    def __init__(self, tool_registry=registry):
        self._registry = tool_registry

    async def execute(self, command: str, **kwargs) -> Dict[str, Any]:
        """Execute a raw shell command via the registered shell tool."""
        tool = self._registry.get("shell")
        if not tool:
            return {"error": "Shell tool not available"}
        try:
            return await tool.execute(command, **kwargs)
        except Exception as e:
            logger.error(f"Command execution failed: {e}")
            return {"error": str(e)}

    async def perform_research(self, query: str) -> List[Dict[str, str]]:
        """Executes a web search for a specific query."""
        tool = self._registry.get("web_search")
        if not tool: return []
        
        res = await tool.execute(query=query)
        return res.get("results", [])

    async def execute_dynamic_tool(self, tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """
        Executes a tool by constructing the command line from its card definition.
        Supports both template-based and default flag-based construction.
        """
        tool = self._registry.get(tool_name)
        if not tool:
            return {"error": f"Tool {tool_name} not found"}
        
        executable = getattr(tool, "executable_path", tool_name)
        cmd = ""

        # 1. Template-based construction
        if hasattr(tool, "command_template") and tool.command_template:
            try:
                # Prepare args for formatting
                safe_args = {k: str(v) for k,v in args.items()}
                safe_args["executable"] = executable
                
                # Inject defaults from config_model if missing
                if hasattr(tool, "config_model"):
                    schema = tool.config_model.model_json_schema()
                    for prop, details in schema.get("properties", {}).items():
                        if prop not in safe_args and "default" in details:
                            safe_args[prop] = str(details["default"])
                
                # Handle boolean flags in template? 
                # Simple approach: User must provide the full flag in the arg if it's a template variable,
                # OR we assume the template is just for positional/value args.
                # For now, we do direct substitution.
                cmd = tool.command_template.format(**safe_args)
            except KeyError as e:
                return {"error": f"Missing argument for command template: {e}"}
            except Exception as e:
                return {"error": f"Template formatting failed: {e}"}
        
        # 2. Default Flag-based construction
        else:
            cmd = executable
            for k, v in args.items():
                if v is True: 
                    cmd += f" --{k}"
                elif v is False: 
                    continue
                elif v: 
                    cmd += f" --{k} {v}" # Check for non-empty values

        logger.info(f"Executing dynamic tool command: {cmd}")
        return await self.execute(cmd)

    async def run_nmap(self, target: str, options: str = "-T4 -F") -> Dict[str, Any]:
        tool = self._registry.get("nmap")
        if not tool:
            return {"error": "Nmap tool not available"}

        res = await tool.execute(target=target, options=options)
        stdout = res.get("stdout", "") or ""
        open_ports, services = self._parse_nmap_stdout(stdout)

        return {
            "open_ports": open_ports,
            "services": services,
            "stdout": stdout,
            "stderr": res.get("stderr", ""),
            "exit_code": res.get("exit_code", 1),
            "command": res.get("command"),
        }

    async def run_masscan(
        self, target: str, ports: str = "1-1000", rate: int = 1000, extra_flags: str = ""
    ) -> Dict[str, Any]:
        """
        Run masscan via the dedicated MasscanTool, falling back gracefully if absent.
        """
        tool = self._registry.get("masscan")
        if not tool:
            return {"error": "Masscan tool not available"}

        res = await tool.execute(
            target=target, ports=ports, rate=rate, extra_flags=extra_flags
        )
        stdout = (res.get("stdout", "") or "").strip()
        open_ports = res.get("open_ports") or []

        return {
            "open_ports": open_ports,
            "stdout": stdout,
            "stderr": res.get("stderr", ""),
            "exit_code": res.get("exit_code", 1),
            "command": res.get("command"),
        }

    async def run_subfinder(self, domain: str) -> List[str]:
        tool = self._registry.get("subfinder")
        if not tool:
            return []
        res = await tool.execute(domain=domain)
        stdout = (res.get("stdout", "") or "").strip()
        if not stdout:
            return []
        return [line.strip() for line in stdout.splitlines() if line.strip()]

    async def run_httpx(self, targets: List[str]) -> List[str]:
        tool = self._registry.get("httpx")
        if not tool:
            return []
        res = await tool.execute(targets=targets)
        stdout = (res.get("stdout", "") or "").strip()
        if not stdout:
            return []
        return [line.strip() for line in stdout.splitlines() if line.strip()]

    async def run_nuclei(self, target: str, options: str = "") -> List[Dict[str, Any]]:
        tool = self._registry.get("nuclei")
        if not tool:
            # Some older/broken registrations may have stored it under "base"
            tool = self._registry.get("base")
        if not tool:
            return []

        res = await tool.execute(target=target, options=options)
        findings = res.get("findings")
        if isinstance(findings, list):
            return findings

        # Fall back to parsing stdout lines if tool didn't provide structured results
        stdout = (res.get("stdout") or res.get("output") or "").strip()
        if not stdout:
            return []
        return [{"severity": "info", "description": line} for line in stdout.splitlines() if line.strip()]

    def _find_wordlist(self, preferred_path: str, fallback_name: str = "common.txt") -> str:
        """
        Smartly locates a wordlist. Checks preferred path, then common system paths.
        Returns a valid path or a default if none found.
        """
        if os.path.exists(preferred_path):
            return preferred_path
            
        common_locations = [
            f"/usr/share/wordlists/{fallback_name}",
            f"/usr/share/wordlists/dirb/{fallback_name}",
            f"/usr/share/wordlists/seclists/Discovery/Web-Content/{fallback_name}",
            f"/usr/share/seclists/Discovery/Web-Content/{fallback_name}",
            os.path.expanduser(f"~/.apex_sentinel/wordlists/{fallback_name}")
        ]
        
        for loc in common_locations:
            if os.path.exists(loc):
                return loc
                
        return preferred_path # Return original if nothing found (let tool fail or handle it)

    async def run_gobuster(self, target: str, wordlist: str = None) -> List[str]:
        """Run Gobuster for directory enumeration."""
        tool = self._registry.get("gobuster")
        if not tool: return []
        
        # Auto-detect wordlist if not provided or invalid
        if not wordlist:
            wordlist = "/usr/share/wordlists/dirb/common.txt"
        
        real_wordlist = self._find_wordlist(wordlist, "common.txt")
        
        cmd_args = f"dir -u {target} -w {real_wordlist} -n -q --no-error"
        res = await self.execute_dynamic_tool("gobuster", {"args": cmd_args})
        
        stdout = (res.get("stdout", "") or "").strip()
        return [line.strip() for line in stdout.splitlines() if line.strip()]

    async def run_sqlmap(self, url: str) -> Dict[str, Any]:
        """Run SQLMap on a specific URL."""
        tool = self._registry.get("sqlmap")
        if not tool: return {}
        
        cmd_args = f"-u {url} --batch --dbs --random-agent"
        return await self.execute_dynamic_tool("sqlmap", {"args": cmd_args})

    async def run_hydra(self, target: str, service: str, port: int) -> List[Dict[str, str]]:
        """Run Hydra for brute-forcing credentials."""
        tool = self._registry.get("hydra")
        if not tool: return []
        
        userlist = self._find_wordlist("/usr/share/wordlists/metasploit/unix_users.txt", "users.txt")
        passlist = self._find_wordlist("/usr/share/wordlists/metasploit/unix_passwords.txt", "passwords.txt")
        
        cmd_args = f"-L {userlist} -P {passlist} {service}://{target}:{port} -t 4 -I -f"
        res = await self.execute_dynamic_tool("hydra", {"args": cmd_args})
        
        # Parse output for credentials
        creds = []
        stdout = res.get("stdout", "")
        for line in stdout.splitlines():
            if "login:" in line and "password:" in line:
                # Parse "login: foo   password: bar"
                parts = line.split()
                try:
                    u_idx = parts.index("login:") + 1
                    p_idx = parts.index("password:") + 1
                    creds.append({"username": parts[u_idx], "password": parts[p_idx], "service": service})
                except: pass
        return creds

    async def analyze_game_headers(self, url: str) -> Dict[str, Any]:
        """
        Analyzes HTTP headers to identify game engine backends (Unity, Unreal, PlayFab).
        """
        tool = self._registry.get("httpx")
        if not tool: return {}
        
        # Run httpx with -probe to get status and headers
        res = await tool.execute(targets=[url], args="-status-code -title -tech-detect -json")
        output = res.get("stdout", "")
        
        detected_engine = "Unknown"
        if "Unity" in output: detected_engine = "Unity WebGL"
        elif "Unreal" in output: detected_engine = "Unreal Engine"
        elif "PlayFab" in output: detected_engine = "Azure PlayFab"
        
        return {"engine": detected_engine, "raw": output}

    async def run_ffuf(self, target: str, wordlist: str = None) -> List[Dict[str, Any]]:
        """Run FFUF fuzzing."""
        tool = self._registry.get("ffuf")
        if not tool: return []
        
        real_wordlist = self._find_wordlist(wordlist or "/usr/share/wordlists/dirb/common.txt")
        
        # Use dynamic execution
        res = await self.execute_dynamic_tool("ffuf", {
            "target": target,
            "wordlist": real_wordlist,
            "status_codes": "200,301,302,403"
        })
        
        results = []
        try:
            # FFUF outputs JSON lines or a JSON object depending on flags. 
            # Our template uses -json which outputs JSON lines usually.
            stdout = res.get("stdout", "")
            for line in stdout.splitlines():
                try:
                    data = json.loads(line)
                    if "url" in data:
                        results.append({
                            "path": data.get("url"),
                            "status": data.get("status"),
                            "length": data.get("length"),
                            "words": data.get("words")
                        })
                except: pass
        except Exception as e:
            logger.error(f"FFUF parse error: {e}")
            
        return results

    async def run_wpscan(self, target: str) -> Dict[str, Any]:
        """Run WPScan."""
        tool = self._registry.get("wpscan")
        if not tool: return {}
        
        res = await self.execute_dynamic_tool("wpscan", {"target": target})
        
        try:
            # WPScan outputs a large JSON object
            data = json.loads(res.get("stdout", "{}"))
            return {
                "version": data.get("version", {}).get("number"),
                "vulnerabilities": data.get("version", {}).get("vulnerabilities", []),
                "plugins": data.get("plugins", {})
            }
        except:
            return {"raw": res.get("stdout")}

    async def run_whatweb(self, target: str) -> List[Dict[str, Any]]:
        """Run WhatWeb fingerprinting."""
        tool = self._registry.get("whatweb")
        if not tool: return []
        
        res = await self.execute_dynamic_tool("whatweb", {"target": target})
        
        try:
            # WhatWeb outputs a JSON array
            return json.loads(res.get("stdout", "[]"))
        except:
            return []

    async def run_commix(self, target: str, level: int = 1) -> Dict[str, Any]:
        """Run Commix for command injection."""
        tool = self._registry.get("commix")
        if not tool: return {}
        return await self.execute_dynamic_tool("commix", {"target": target, "level": level})

    async def run_searchsploit(self, query: str) -> List[Dict[str, Any]]:
        """Search Exploit-DB."""
        tool = self._registry.get("searchsploit")
        if not tool: return []
        
        res = await self.execute_dynamic_tool("searchsploit", {"query": query})
        try:
            return json.loads(res.get("stdout", "[]"))
        except:
            return [{"raw": res.get("stdout")}]

    async def run_msfvenom(self, payload: str, lhost: str, lport: str, format: str = "elf", outfile: str = "payload.elf") -> Dict[str, Any]:
        """Generate payload with msfvenom."""
        tool = self._registry.get("msfvenom")
        if not tool: return {}
        
        return await self.execute_dynamic_tool("msfvenom", {
            "payload": payload,
            "lhost": lhost,
            "lport": lport,
            "format": format,
            "outfile": outfile
        })

    async def run_secretsdump(self, target: str, domain: str = "WORKGROUP", user: str = "Administrator", password: str = "") -> Dict[str, Any]:
        """Dump secrets using Impacket."""
        tool = self._registry.get("impacket-secretsdump")
        if not tool: return {}
        
        return await self.execute_dynamic_tool("impacket-secretsdump", {
            "target": target,
            "domain": domain,
            "user": user,
            "password": password
        })

    async def run_psexec(self, target: str, command: str, domain: str = "WORKGROUP", user: str = "Administrator", password: str = "") -> Dict[str, Any]:
        """Execute command via PsExec."""
        tool = self._registry.get("impacket-psexec")
        if not tool: return {}
        
        return await self.execute_dynamic_tool("impacket-psexec", {
            "target": target,
            "command": command,
            "domain": domain,
            "user": user,
            "password": password
        })

    async def run_tcpdump(self, interface: str = "eth0", count: int = 100, outfile: str = "capture.pcap") -> Dict[str, Any]:
        """Run tcpdump packet capture."""
        tool = self._registry.get("tcpdump")
        if not tool: return {}
        return await self.execute_dynamic_tool("tcpdump", {"interface": interface, "count": count, "outfile": outfile})

    async def run_tshark(self, interface: str = "eth0", duration: int = 60, outfile: str = "tshark.pcap") -> Dict[str, Any]:
        """Run tshark packet capture."""
        tool = self._registry.get("tshark")
        if not tool: return {}
        return await self.execute_dynamic_tool("tshark", {"interface": interface, "duration": duration, "outfile": outfile})

    async def run_aircrack(self, pcap_file: str, wordlist: str = "/usr/share/wordlists/rockyou.txt") -> Dict[str, Any]:
        """Run aircrack-ng."""
        tool = self._registry.get("aircrack-ng")
        if not tool: return {}
        return await self.execute_dynamic_tool("aircrack-ng", {"pcap_file": pcap_file, "wordlist": wordlist})

    async def run_responder(self, interface: str = "eth0") -> Dict[str, Any]:
        """Run Responder."""
        tool = self._registry.get("responder")
        if not tool: return {}
        return await self.execute_dynamic_tool("responder", {"interface": interface})

    async def run_crunch(self, min_len: int, max_len: int, charset: str = "abcdef12345", outfile: str = "wordlist.txt") -> Dict[str, Any]:
        """Generate wordlist with Crunch."""
        tool = self._registry.get("crunch")
        if not tool: return {}
        return await self.execute_dynamic_tool("crunch", {
            "min": min_len, 
            "max": max_len, 
            "charset": charset, 
            "outfile": outfile
        })

    async def run_spray(self, userlist: str, passlist: str, service: str = "smb", outfile: str = "spray_results.txt") -> Dict[str, Any]:
        """Run password spraying."""
        tool = self._registry.get("spray")
        if not tool: return {}
        return await self.execute_dynamic_tool("spray", {
            "userlist": userlist,
            "passlist": passlist,
            "service": service,
            "outfile": outfile
        })

    @staticmethod
    def _parse_nmap_stdout(stdout: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """
        Parse classic Nmap stdout into:
        - open_ports: [{port, proto, service}]
        - services:   [{port, name, version}]
        """
        open_ports: list[dict[str, Any]] = []
        services: list[dict[str, Any]] = []

        in_table = False
        for raw in stdout.splitlines():
            line = raw.rstrip("\n")

            if line.startswith("PORT ") and "STATE" in line and "SERVICE" in line:
                in_table = True
                continue
            if in_table and (not line.strip() or line.startswith("Nmap done:") or line.startswith("Service detection performed")):
                in_table = False
                continue
            if not in_table:
                continue

            # Typical row: "22/tcp  open  ssh  OpenSSH 8.2p1 Ubuntu 4ubuntu0.9 (Ubuntu Linux; protocol 2.0)"
            parts = re.split(r"\s+", line.strip())
            if len(parts) < 3:
                continue

            port_proto = parts[0]
            state = parts[1]
            service = parts[2]
            if state != "open":
                continue

            m = re.match(r"^(?P<port>\d+)\/(?P<proto>\w+)$", port_proto)
            if not m:
                continue

            port = int(m.group("port"))
            proto = m.group("proto")
            version = " ".join(parts[3:]).strip() if len(parts) > 3 else ""

            open_ports.append({"port": port, "proto": proto, "service": service})
            services.append({"port": port, "name": service, "version": version})

        return open_ports, services
