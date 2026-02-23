import logging
import re
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from apex_sentinel.tools.base import BaseTool
from apex_sentinel.tools.registry import registry

logger = logging.getLogger(__name__)


class MasscanConfig(BaseModel):
    target: str = Field(..., description="Target IP / CIDR (e.g. 192.168.1.0/24)")
    ports: str = Field("1-1000", description="Ports to scan, e.g. 80,443 or 1-65535")
    rate: int = Field(1000, description="Packets per second (be careful on WAN)")
    extra_flags: str = Field(
        "",
        description="Additional raw flags (advanced), e.g. --banners --wait 5",
    )
    targets_file: Optional[str] = Field(
        None, description="Optional file with targets (masscan -iL)"
    )


class MasscanTool(BaseTool):
    """
    High-speed port scanner (masscan).
    """

    tool_name = "masscan"
    category = "Recon"

    @property
    def config_model(self):
        return MasscanConfig

    async def execute(self, **kwargs) -> Dict[str, Any]:
        """
        Execute masscan with a constrained, friendly config.
        """
        cfg = MasscanConfig(**kwargs)

        parts: List[str] = ["masscan"]
        if cfg.targets_file:
            parts.extend(["-iL", cfg.targets_file])
        else:
            parts.append(cfg.target)

        if cfg.ports:
            parts.extend(["-p", cfg.ports])

        parts.extend(["--rate", str(cfg.rate)])

        extra = (cfg.extra_flags or "").strip()
        if extra:
            parts.extend(extra.split())

        command = " ".join(parts)

        shell = registry.get("shell")
        if not shell:
            return {"error": "Shell tool not available", "command": command}

        try:
            res = await shell.execute(command)
        except Exception as e:  # pragma: no cover - defensive
            logger.error(f"Masscan execution failed: {e}")
            return {"error": str(e), "command": command}

        stdout = res.get("stdout", "") or ""
        stderr = res.get("stderr", "") or ""
        open_ports = self._parse_masscan(stdout)

        return {
            "stdout": stdout,
            "stderr": stderr,
            "exit_code": res.get("exit_code", 1),
            "command": command,
            "open_ports": open_ports,
        }

    @staticmethod
    def _parse_masscan(stdout: str) -> List[Dict[str, Any]]:
        """
        Parse lines like:
          Discovered open port 22/tcp on 192.168.1.10
        """
        results: List[Dict[str, Any]] = []
        pattern = re.compile(
            r"Discovered open port (?P<port>\d+)\/(?P<proto>\w+) on (?P<host>\S+)"
        )
        for line in stdout.splitlines():
            m = pattern.search(line)
            if not m:
                continue
            results.append(
                {
                    "port": int(m.group("port")),
                    "proto": m.group("proto"),
                    "host": m.group("host"),
                }
            )
        return results


registry.register_tool(MasscanTool())

