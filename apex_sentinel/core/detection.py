import asyncio
import logging
import json
from typing import List, Dict, Any
from apex_sentinel.ai.pentester_system_prompt import PENTESTER_SYSTEM_PROMPT
from apex_sentinel.ai.llm_client import llm_client # Import the new global LLM client
from langchain_core.messages import HumanMessage, SystemMessage # Import BaseMessage types

logger = logging.getLogger(__name__)

class AdvancedVulnerabilityDetector:
    """Uses AI to analyze and correlate vulnerability findings."""

    def __init__(self):
        # No longer need to manually initialize LLM here
        pass

    async def detect_vulnerabilities(self, analysis_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Analyze findings using AI to detect complex vulnerabilities.

        Args:
            analysis_data: Data containing scan results and context

        Returns:
            List of detected vulnerabilities with AI analysis
        """
        # Rely on the global llm_client for configuration check
        if not (llm_client._llm_chat_instance or llm_client._chat_model_name):
             logger.error("No LLM configured for vulnerability analysis through centralized client")
             return []

        prompt_content = self._build_analysis_prompt(analysis_data)
        messages = [SystemMessage(content=PENTESTER_SYSTEM_PROMPT), HumanMessage(content=prompt_content)] # Use actual system prompt if desired

        try:
            # Use the centralized LLM client for chat invocation
            response_content = await llm_client.ainvoke_chat(messages)
            if isinstance(response_content, str) and response_content.startswith("Error:"):
                logger.error(f"Vulnerability analysis failed: {response_content}")
                return []
            # Assuming ainvoke_chat returns a LangChain response object or string content
            content_to_parse = response_content.content if hasattr(response_content, 'content') else response_content
            return self._parse_analysis_response(content_to_parse)
        except Exception as e:
            logger.error(f"Vulnerability analysis failed: {e}")
            return []

    def _build_analysis_prompt(self, analysis_data: Dict[str, Any]) -> str:
        """Build prompt for AI vulnerability analysis"""
        prompt = f"""
You are an expert penetration tester analyzing security findings.

Analyze these findings and identify complex vulnerabilities, attack chains, and business impact:

{json.dumps(analysis_data, indent=2)}

Provide detailed analysis including:
- Complex vulnerability chains
- Business impact assessment
- Exploitation difficulty
- Recommended remediation
"""
        return prompt

    def _parse_analysis_response(self, response: str) -> List[Dict[str, Any]]:
        """Parse AI response into structured vulnerabilities"""
        # Simple parsing - in real implementation would use structured output
        vulnerabilities = []
        lines = response.split("\n")
        current_vuln = None

        for line in lines:
            if line.startswith("**Vulnerability:**"):
                if current_vuln:
                    vulnerabilities.append(current_vuln)
                current_vuln = {"description": line[len("**Vulnerability:**"):].strip()}
            elif current_vuln and line.startswith("**Impact:**"):
                current_vuln["impact"] = line[len("**Impact:**"):].strip()
            elif current_vuln and line.startswith("**Difficulty:**"):
                current_vuln["difficulty"] = line[len("**Difficulty:**"):].strip()
            elif current_vuln and line.startswith("**Remediation:**"):
                current_vuln["remediation"] = line[len("**Remediation:**"):].strip()

        if current_vuln:
            vulnerabilities.append(current_vuln)

        return vulnerabilities
