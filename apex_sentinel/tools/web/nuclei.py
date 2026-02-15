import json
import asyncio
import logging
import shutil
from typing import Dict, Any, List
from apex_sentinel.tools.base import BaseTool
from apex_sentinel.core.config import settings
from apex_sentinel.utils.retry import retry_with_backoff
from apex_sentinel.models.core import Target

logger = logging.getLogger(__name__)

class NucleiTool(BaseTool):
    name: str = "nuclei"
    description: str = "Web vulnerability scanner using Nuclei"

    def validate_input(self, **kwargs) -> bool:
        if "target" not in kwargs:
            return False
            
        target = kwargs["target"]
        # Reuse Target model validation
        try:
            try:
                Target(ip=target)
                return True
            except ValueError:
                Target(domain=target)
                return True
        except ValueError:
            return False

    def get_input_schema(self) -> Dict[str, Any]:
        """Return JSON schema for Nuclei tool inputs."""
        return {
            "type": "object",
            "properties": {
                "target": {
                    "type": "string",
                    "description": "URL or domain to scan for vulnerabilities",
                    "pattern": "^(https?://)?(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\\.)+[a-zA-Z]{2,63}(?:/[\\w\\-\\._~:/?#\\[\\]@!\\$&'\\(\\)\\*\\+,;=.]+)?$|^(https?://)?(?:[0-9]{1,3}\\.){3}[0-9]{1,3}(?::[0-9]{1,5})?(?:/[\\w\\-\\._~:/?#\\[\\]@!\\$&'\\(\\)\\*\\+,;=.]+)?$"
                },
                "templates": {
                    "type": "string",
                    "description": "Nuclei templates to use (e.g., 'cves', 'misconfigurations', 'technologies')",
                    "default": "cves",
                    "pattern": "^[a-zA-Z0-9_,\\-\\./]+$"
                }
            },
            "required": ["target"],
            "additionalProperties": False
        }

    @retry_with_backoff(retries=2, backoff_in_seconds=5.0, exceptions=(TimeoutError, RuntimeError))
    async def execute(self, **kwargs) -> Dict[str, Any]:
        target = kwargs.get("target")
        templates = kwargs.get("templates", "cves")
        
        # Input validation is now handled in run() via validate_input()

        nuclei_path = settings.nuclei_path
        if not shutil.which(nuclei_path):
            raise RuntimeError(f"Nuclei binary not found at {nuclei_path}")

        # Construct command
        # -json for JSON output
        # -t for templates
        # -silent to reduce noise
        cmd = [
            nuclei_path,
            "-target", target,
            "-t", templates,
            "-json",
            "-silent"
        ]

        logger.info(f"Running Nuclei: {' '.join(cmd)}")
        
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
        
        # SANITIZATION START
        stdout_str = self._sanitize_output(stdout.decode(errors='replace'))
        stderr_str = self._sanitize_output(stderr.decode(errors='replace'))
        # SANITIZATION END
        
        if process.returncode != 0:
            logger.error(f"Nuclei failed: {stderr_str}")
            raise RuntimeError(f"Nuclei scan failed: {stderr_str}")

        results = []
        for line in stdout_str.splitlines():
            if line.strip():
                try:
                    data = json.loads(line)
                    info = data.get("info", {})
                    classification = info.get("classification", {})
                    
                    # Extract CVE ID safely
                    cve_ids = classification.get("cve-id")
                    cve_id = None
                    if isinstance(cve_ids, list) and cve_ids:
                        cve_id = cve_ids[0]
                    elif isinstance(cve_ids, str):
                        cve_id = cve_ids

                    # Flatten for agent consumption
                    vuln = {
                        "template_id": data.get("template-id"),
                        "cve_id": cve_id,
                        "name": info.get("name"),
                        "severity": info.get("severity"),
                        "description": info.get("description"),
                        "matched_at": data.get("matched-at"),
                        "raw": data
                    }
                    results.append(vuln)
                except json.JSONDecodeError:
                    continue

        return {
            "target": target,
            "vulnerabilities": results,
            "count": len(results)
        }
