import asyncio
import logging
from typing import Dict, Any
from apex_sentinel.tools.base import BaseTool
from apex_sentinel.tools.registry import registry  # Added missing import

logger = logging.getLogger(__name__)

class NucleiTool(BaseTool):
    """Nuclei vulnerability scanner."""

    tool_name = "nuclei"

    async def execute(self, target: str) -> Dict[str, Any]:
        """Execute Nuclei vulnerability scan.

        Args:
            target: Target URL or IP

        Returns:
            Dictionary with command output
        """
        command = f"nuclei -silent -target {target}"
        shell_tool = registry.get("shell")

        if not shell_tool:
            return {"error": "Shell tool not available"}

        try:
            result = await shell_tool.execute(command)
            return self._parse_nuclei_result(result)
        except Exception as e:
            logger.error(f"Nuclei execution failed: {e}")
            return {"error": str(e)}

    def _parse_nuclei_result(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Parse Nuclei result into structured format"""
        if "error" in result:
            return result

        # Simple parsing - in real implementation would be more sophisticated
        findings = []
        for line in result.get("stdout", "").splitlines():
            if line.strip():
                findings.append({
                    "finding": line.strip(),
                    "severity": self._extract_severity(line)
                })

        return {
            "findings": findings,
            "exit_code": result.get("exit_code", 0)
        }

    def _extract_severity(self, line: str) -> str:
        """Extract severity from Nuclei output line"""
        # Simple heuristic - in real implementation would be more sophisticated
        if "[high]" in line.lower():
            return "high"
        elif "[medium]" in line.lower():
            return "medium"
        elif "[low]" in line.lower():
            return "low"
        else:
            return "info"
