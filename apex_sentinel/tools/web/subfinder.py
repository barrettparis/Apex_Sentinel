import asyncio
import shutil
import logging
from typing import Dict, Any, List
from apex_sentinel.tools.base import BaseTool
from apex_sentinel.core.config import settings

class SubfinderTool(BaseTool):
    name = "subfinder"
    description = "Subdomain enumeration tool"

    def validate_input(self, **kwargs) -> bool:
        # Accept either target or domain
        return "target" in kwargs or "domain" in kwargs

    async def execute(self, **kwargs) -> Dict[str, Any]:
        target = kwargs.get("target") or kwargs.get("domain")
        
        if not shutil.which(settings.subfinder_path):
            logging.warning(f"Subfinder binary not found at {settings.subfinder_path}")
            return {"subdomains": [target], "error": "Binary not found"}

        # -d: domain
        # -silent: only output subdomains
        cmd = [settings.subfinder_path, "-d", target, "-silent"]
        
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                err_msg = stderr.decode(errors='replace')
                logging.error(f"Subfinder failed: {err_msg}")
                return {"subdomains": [target], "error": err_msg}
                
            subdomains = [line.strip() for line in stdout.decode(errors='replace').splitlines() if line.strip()]
            
            # Ensure original domain is included in the list
            if target not in subdomains:
                subdomains.append(target)
                
            return {"subdomains": subdomains, "count": len(subdomains)}
            
        except Exception as e:
            logging.error(f"Subfinder execution error: {e}")
            return {"subdomains": [target], "error": str(e)}
