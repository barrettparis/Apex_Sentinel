import asyncio
import logging
from typing import List, Dict, Any
import json
from apex_sentinel.ai.pentester_system_prompt import PENTESTER_SYSTEM_PROMPT

logger = logging.getLogger(__name__)

class AdvancedVulnerabilityDetector:
    """
    Uses AI to analyze and correlate vulnerability findings.
    """
    
    def __init__(self):
        self.llm = self._get_llm()
    
    def _get_llm(self):
        """Get LLM instance for analysis"""
        from apex_sentinel.core.config import settings
        from langchain_openai import ChatOpenAI
        from langchain_anthropic import ChatAnthropic
        
        llm = None
        if settings.openai_api_key:
            llm = ChatOpenAI(api_key=settings.openai_api_key, model="gpt-4o-mini", temperature=0.7)
        elif settings.anthropic_api_key:
            llm = ChatAnthropic(api_key=settings.anthropic_api_key, model="claude-3-sonnet-20240229", temperature=0.7)
        
        return llm
    
    async def detect_vulnerabilities(self, analysis_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Analyze findings using AI to detect complex vulnerabilities.
        
        Args:
            analysis_data: Data containing scan results and context
            
        Returns:
            List of detected vulnerabilities with AI analysis
        """
        if not self.llm:
            logger.error("No LLM configured for vulnerability analysis")
            return []
        
        prompt = self._build_analysis_prompt(analysis_data)
        
        try:
            response = await self.llm.ainvoke([{"role": "user", "content": prompt}])
            return self._parse_analysis_response(response.content)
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
                current_vuln = {"title": line.split("**Vulnerability:**")[1].strip()}
            elif current_vuln and line.startswith("Severity:"):
                current_vuln["severity"] = line.split("Severity:")[1].strip()
            elif current_vuln and line.startswith("Description:"):
                current_vuln["description"] = line.split("Description:")[1].strip()
            elif current_vuln and line.startswith("Impact:"):
                current_vuln["impact"] = line.split("Impact:")[1].strip()
            elif current_vuln and line.startswith("Remediation:"):
                current_vuln["remediation"] = line.split("Remediation:")[1].strip()
        
        if current_vuln:
            vulnerabilities.append(current_vuln)
        
        return vulnerabilities
