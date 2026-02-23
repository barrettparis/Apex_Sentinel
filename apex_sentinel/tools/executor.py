import logging
import re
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
