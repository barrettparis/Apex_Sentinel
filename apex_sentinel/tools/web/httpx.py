import asyncio
import shutil
import logging
import json
from typing import List, Dict, Any
from apex_sentinel.tools.base import BaseTool
from apex_sentinel.core.config import settings

class HttpxTool(BaseTool):
    name = "httpx"
    description = "Web probe and technology fingerprinting"

    def validate_input(self, **kwargs) -> bool:
        return "targets" in kwargs and isinstance(kwargs["targets"], list) and len(kwargs["targets"]) > 0

    def get_input_schema(self) -> Dict[str, Any]:
        """Return JSON schema for HTTPX tool inputs."""
        return {
            "type": "object",
            "properties": {
                "targets": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "pattern": "^(https?://)?(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\\.)+[a-zA-Z]{2,63}(?:/[\\w\\-\\._~:/?#\\[\\]@!\\$&'\\(\\)\\*\\+,;=.]+)?$|^(https?://)?(?:[0-9]{1,3}\\.){3}[0-9]{1,3}(?::[0-9]{1,5})?(?:/[\\w\\-\\._~:/?#\\[\\]@!\\$&'\\(\\)\\*\\+,;=.]+)?$"
                    },
                    "description": "List of URLs or domains to probe",
                    "minItems": 1
                }
            },
            "required": ["targets"],
            "additionalProperties": False
        }

    async def execute(self, targets: List[str], **kwargs) -> List[str]:
        if not shutil.which(settings.httpx_path):
            logging.warning("HTTPX not found")
            return targets

        # Pass targets via stdin
        cmd = [settings.httpx_path, "-silent", "-json"]
        
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            input_data = "\n".join(targets).encode()
            stdout, stderr = await process.communicate(input=input_data)
            
            live_urls = []
            for line in stdout.decode().splitlines():
                try:
                    data = json.loads(line)
                    if "url" in data:
                        live_urls.append(data["url"])
                except:
                    continue
                    
            return live_urls if live_urls else targets
            
        except Exception as e:
            logging.error(f"HTTPX execution error: {e}")
            return targets
