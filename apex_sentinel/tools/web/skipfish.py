import asyncio
import logging
import os
import shutil
import uuid
import shlex
from typing import Dict, Any
from apex_sentinel.tools.base import BaseTool

logger = logging.getLogger(__name__)

class SkipfishTool(BaseTool):
    name = "skipfish"
    description = "Active web application security reconnaissance tool. Generates an interactive sitemap and checks for vulnerabilities."

    def get_input_schema(self) -> Dict[str, Any]:
        """Return JSON schema for Skipfish tool inputs."""
        return {
            "type": "object",
            "properties": {
                "target": {
                    "type": "string",
                    "description": "Target URL to scan (must start with http:// or https://)",
                    "pattern": "^https?://(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\\.)+[a-zA-Z]{2,63}(?:/[\\w\\-\\._~:/?#\\[\\]@!\\$&'\\(\\)\\*\\+,;=.]+)?$|^https?://(?:[0-9]{1,3}\\.){3}[0-9]{1,3}(?::[0-9]{1,5})?(?:/[\\w\\-\\._~:/?#\\[\\]@!\\$&'\\(\\)\\*\\+,;=.]+)?$"
                }
            },
            "required": ["target"],
            "additionalProperties": False
        }

    async def execute(self, target: str, **kwargs) -> Dict[str, Any]:
        if not shutil.which("skipfish"):
            return {"error": "skipfish executable not found in PATH"}

        # Create unique output directory (skipfish requires non-existent dir)
        output_dir = f"/tmp/skipfish_{uuid.uuid4().hex[:8]}"
        
        # Locate a wordlist to prevent "unable to load dictionary" errors
        # Common locations for skipfish dictionaries
        wordlist_path = None
        common_paths = [
            "/usr/share/skipfish/dictionaries/minimal.wl",
            "/usr/share/skipfish/dictionaries/default.wl",
            "/usr/share/wordlists/skipfish/minimal.wl"
        ]
        
        for path in common_paths:
            if os.path.exists(path):
                wordlist_path = path
                break
        
        # Construct command parts
        # -u: suppress crawl stats (unattended mode)
        # -k 10m: duration limit
        # -m 5: max concurrent connections per IP (safety)
        cmd_parts = ["skipfish", "-o", output_dir, "-u", "-k", "10m", "-m", "5"]
        
        if wordlist_path:
            cmd_parts.extend(["-S", wordlist_path])
        else:
            # If no dictionary found, use /dev/null to suppress dictionary errors
            logger.warning("No skipfish dictionary found. Running without wordlist.")
            cmd_parts.extend(["-S", "/dev/null"])

        # Append target
        cmd_parts.append(target)
        
        # Join with quoting to prevent shell injection or parsing errors
        cmd = " ".join(shlex.quote(part) for part in cmd_parts)
        
        logger.info(f"Running skipfish: {cmd}")

        try:
            process = await asyncio.create_subprocess_shell(
                cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            # 10 minute timeout matching the -k flag + buffer
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=610)
            
            stdout_str = stdout.decode(errors='replace')
            stderr_str = stderr.decode(errors='replace')

            # Check for specific skipfish startup errors
            if process.returncode != 0:
                logger.error(f"Skipfish failed with code {process.returncode}")
                return {
                    "error": f"Skipfish failed (Code {process.returncode})",
                    "stderr": stderr_str,
                    "stdout": stdout_str
                }

            return {
                "stdout": stdout_str,
                "stderr": stderr_str,
                "output_dir": output_dir,
                "returncode": process.returncode,
                "report_path": os.path.join(output_dir, "index.html")
            }

        except asyncio.TimeoutError:
            return {"error": "Skipfish scan timed out"}
        except Exception as e:
            logger.error(f"Skipfish execution error: {e}")
            return {"error": str(e)}

    def validate_input(self, target: str = None, **kwargs) -> bool:
        return bool(target and isinstance(target, str) and target.startswith(("http://", "https://")))
