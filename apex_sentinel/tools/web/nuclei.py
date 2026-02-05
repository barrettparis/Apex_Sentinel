import asyncio
import shutil
import logging
import json
import subprocess
from datetime import datetime
from typing import Optional

from apex_sentinel.tools.base import BaseTool
from apex_sentinel.models.core import Vulnerability
from apex_sentinel.core.config import settings

class NucleiTool(BaseTool):
    name = "nuclei"
    description = "Web vulnerability scanner using Nuclei"

    def __init__(self):
        if not shutil.which(settings.nuclei_path):
            logging.warning(f"Nuclei binary not found at {settings.nuclei_path}")
        else:
            # Auto-update templates on initialization
            try:
                subprocess.run(
                    [settings.nuclei_path, "-update-templates"], 
                    stdout=subprocess.DEVNULL, 
                    stderr=subprocess.DEVNULL,
                    timeout=60
                )
            except Exception as e:
                logging.warning(f"Failed to update nuclei templates: {e}")

    def validate_input(self, **kwargs) -> bool:
        return "target" in kwargs

    async def execute(self, target: str, templates: str = "cves", **kwargs) -> dict:
        """
        Run nuclei vulnerability scanner
        """
        if not shutil.which(settings.nuclei_path):
            raise RuntimeError("Nuclei is not installed")

        logging.info(f"Starting nuclei scan on {target} with templates={templates}")

        # Build command
        cmd = [
            settings.nuclei_path,
            "-target", target,
            "-json",
            "-silent"
        ]
        
        # Handle template selection
        if templates == "cves":
            cmd.extend(["-tags", "cve"])
        elif templates in ["critical", "high", "medium", "low"]:
            cmd.extend(["-severity", templates])
        else:
            cmd.extend(["-t", templates])

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            # 10 minute timeout
            try:
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=600)
            except asyncio.TimeoutError:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                raise TimeoutError("Nuclei scan timed out")

            if stderr and b"error" in stderr.lower() and process.returncode != 0:
                logging.warning(f"Nuclei stderr: {stderr.decode()}")

            return self._parse_output(stdout.decode())

        except Exception as e:
            logging.error(f"Error executing nuclei: {str(e)}")
            raise

    def _parse_output(self, json_output: str) -> dict:
        vulnerabilities = []
        
        for line in json_output.splitlines():
            if not line.strip():
                continue
            
            try:
                data = json.loads(line)
                info = data.get("info", {})
                
                # Extract CVE ID if available
                cve_ids = info.get("classification", {}).get("cve-id", [])
                cve_id = cve_ids[0] if cve_ids else None
                
                # Fallback to template ID if no CVE
                if not cve_id:
                    cve_id = data.get("template-id")

                vuln = Vulnerability(
                    cve_id=cve_id,
                    severity=info.get("severity", "unknown"),
                    description=info.get("description") or info.get("name", "No description"),
                    affected_service=data.get("matched-at")
                )
                vulnerabilities.append(vuln)
                
            except json.JSONDecodeError:
                continue
            except Exception as e:
                logging.warning(f"Error parsing nuclei output line: {e}")
                continue

        return {
            "vulnerabilities": [v.to_dict() for v in vulnerabilities],
            "count": len(vulnerabilities),
            "timestamp": datetime.now().isoformat()
        }
