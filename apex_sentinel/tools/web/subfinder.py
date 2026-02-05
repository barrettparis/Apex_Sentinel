import asyncio
import shutil
import logging
from typing import List
from apex_sentinel.tools.base import BaseTool
from apex_sentinel.core.config import settings

class SubfinderTool(BaseTool):
    name = "subfinder"
    description = "Subdomain enumeration tool"

    def validate_input(self, **kwargs) -> bool:
        return "domain" in kwargs

    async def execute(self, domain: str, **kwargs) -> List[str]:
        if not shutil.which(settings.subfinder_path):
            logging.warning("Subfinder not found")
            return [domain]

        cmd = [settings.subfinder_path, "-d", domain, "-silent"]
        
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                logging.error(f"Subfinder failed: {stderr.decode()}")
                return [domain]
                
            subdomains = [line.strip() for line in stdout.decode().splitlines() if line.strip()]
            # Ensure original domain is included
            if domain not in subdomains:
                subdomains.append(domain)
                
            return subdomains
        except Exception as e:
            logging.error(f"Subfinder execution error: {e}")
            return [domain]
