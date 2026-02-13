import asyncio
import logging
import shutil
import uuid
from typing import Dict, Any
from apex_sentinel.tools.base import BaseTool

logger = logging.getLogger(__name__)

class SkipfishTool(BaseTool):
    name = "skipfish"
    description = "Active web application security reconnaissance tool. Generates an interactive sitemap and checks for vulnerabilities."

    async def execute(self, target: str, **kwargs) -> Dict[str, Any]:
        if not shutil.which("skipfish"):
            return {"error": "skipfish executable not found in PATH"}

        # Create unique output directory (skipfish requires non-existent dir)
        output_dir = f"/tmp/skipfish_{uuid.uuid4().hex[:8]}"
        
        # -u: suppress crawl stats (cleaner stdout)
        # -k: duration limit (safety) - e.g., 10m
        cmd = f"skipfish -o {output_dir} -u -k 10m {target}"
        
        logger.info(f"Running skipfish: {cmd}")

        try:
            process = await asyncio.create_subprocess_shell(
                cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            # 10 minute timeout matching the -k flag
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=610)
            
            return {
                "stdout": stdout.decode(errors='replace'),
                "stderr": stderr.decode(errors='replace'),
                "output_dir": output_dir,
                "returncode": process.returncode
            }
        except asyncio.TimeoutError:
            return {"error": "Skipfish scan timed out"}
        except Exception as e:
            logger.error(f"Skipfish error: {e}")
            return {"error": str(e)}

    def validate_input(self, target: str = None, **kwargs) -> bool:
        return bool(target and isinstance(target, str) and target.startswith(("http://", "https://")))
