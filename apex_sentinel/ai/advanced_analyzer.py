import os
import requests
from typing import Optional, Dict, Any, List

from .pentester_system_prompt import (
    PENTESTER_SYSTEM_PROMPT,
    WEB_APPLICATION_SPECIALIST_PROMPT,
    NETWORK_INFRASTRUCTURE_SPECIALIST_PROMPT,
    API_SECURITY_SPECIALIST_PROMPT,
    CLOUD_SECURITY_SPECIALIST_PROMPT,
)


class AdvancedVulnerabilityAnalyzer:
    """
    Advanced vulnerability analyzer using OpenRouter with Gemini/other models
    as an expert penetration tester.
    """
    
    SPECIALIST_PROMPTS = {
        'general': PENTESTER_SYSTEM_PROMPT,
        'web': WEB_APPLICATION_SPECIALIST_PROMPT,
        'network': NETWORK_INFRASTRUCTURE_SPECIALIST_PROMPT,
        'api': API_SECURITY_SPECIALIST_PROMPT,
        'cloud': CLOUD_SECURITY_SPECIALIST_PROMPT,
    }
    
    # OpenRouter endpoint
    OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
    
    def __init__(
        self,
        openrouter_api_key: Optional[str] = None,
        model: str = "openrouter/google/gemini-3-pro-preview",
        specialist: str = 'general'
    ):
        """
        Initialize the analyzer with OpenRouter API.
        
        Args:
            openrouter_api_key: OpenRouter API key (uses OPENROUTER_API_KEY env var if not provided)
            model: Model to use (default: Google Gemini 3 Pro Preview)
            specialist: Type of specialist ('general', 'web', 'network', 'api', 'cloud')
        """
        api_key = openrouter_api_key or os.getenv('OPENROUTER_API_KEY')
        if not api_key:
            raise ValueError(
                "OpenRouter API key not provided.\n"
                "Set it with: export OPENROUTER_API_KEY='sk-or-...'\n"
                "Or get one from: https://openrouter.ai/keys"
            )
        
        self.api_key = api_key
        self.model = model
        self.specialist = specialist
        self.system_prompt = self.SPECIALIST_PROMPTS.get(specialist, PENTESTER_SYSTEM_PROMPT)
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": "https://apex-sentinel.local",
            "X-Title": "Apex Sentinel",
            "Content-Type": "application/json"
        }
    
    def analyze_game_vulnerabilities(self, scan_findings: List[Dict[str, Any]]) -> str:
        """
        Analyze game API vulnerabilities with a focus on generating custom attack methods.
        """
        summary = self._format_findings(scan_findings)
        
        # Use a specific system prompt to avoid the generic report structure
        game_system_prompt = "You are a specialized Game API Security Expert. You output ONLY valid JSON. You do not write reports."

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": game_system_prompt
                },
                {
                    "role": "user",
                    "content": f"""
The following vulnerabilities were discovered during a game-API scan:

{summary}

Generate custom attack methods and payloads.
Respond ONLY with structured JSON (no markdown). Use the keys:
    "exploit_chain": "string description",
    "payloads": ["list of specific curl/http commands"],
    "poc": "code snippet",
    "impact": "string",
    "remediation": "string"
"""
                }
            ],
            "temperature": 0.2, # Lower temperature for more deterministic JSON
            "max_tokens": 4000
        }
        
        try:
            response = requests.post(
                self.OPENROUTER_API_URL,
                headers=self.headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            
            data = response.json()
            if 'choices' in data and len(data['choices']) > 0:
                return data['choices'][0]['message']['content']
            else:
                return f"Error: Unexpected response format: {data}"
                
        except requests.exceptions.RequestException as e:
            return f"Error calling OpenRouter API: {str(e)}"
    
    def analyze_scan_results(self, scan_findings: List[Dict[str, Any]]) -> str:
        """
        Analyze nmap/scan findings as an expert penetration tester.
        
        Args:
            scan_findings: List of vulnerabilities found
        
        Returns:
            Expert-level vulnerability analysis
        """
        findings_text = self._format_findings(scan_findings)
        
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": self.system_prompt
                },
                {
                    "role": "user",
                    "content": f"""
You are analyzing penetration test results from an authorized security assessment.

FINDINGS DISCOVERED:
{findings_text}

Provide a detailed expert penetration testing analysis including:

1. **Attack Chain:** Show how these vulnerabilities can be chained together
2. **Exploitation Techniques:** Exact methods to exploit each vulnerability
3. **Proof of Concept:** Working commands/code to verify each finding
4. **Business Impact:** Quantify the potential damage
5. **Remediation Priority:** Step-by-step fix instructions prioritized by criticality
6. **Verification Testing:** How to test that each fix actually works
7. **Industry References:** CVE/CWE/OWASP classifications

Be specific, technical, and immediately actionable. This is for a legitimate 
security assessment to help the organization defend itself.
"""
                }
            ],
            "temperature": 0.7,
            "max_tokens": 4000
        }
        
        try:
            response = requests.post(
                self.OPENROUTER_API_URL,
                headers=self.headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            
            data = response.json()
            if 'choices' in data and len(data['choices']) > 0:
                return data['choices'][0]['message']['content']
            else:
                return f"Error: Unexpected response format: {data}"
                
        except requests.exceptions.RequestException as e:
            return f"Error calling OpenRouter API: {str(e)}"
    
    def generate_remediation_steps(self, vulnerability: Dict[str, Any]) -> str:
        """
        Generate detailed remediation steps for a specific vulnerability.
        
        Args:
            vulnerability: Dictionary with vulnerability details
        
        Returns:
            Step-by-step remediation instructions
        """
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": self.system_prompt
                },
                {
                    "role": "user",
                    "content": f"""
A penetration test found this vulnerability in our organization's environment:

Service: {vulnerability.get('service', 'Unknown')}
Port: {vulnerability.get('port', 'Unknown')}
Vulnerability: {vulnerability.get('title', 'Unknown')}
Description: {vulnerability.get('description', '')}
CVSS Score: {vulnerability.get('cvss_score', 'Unknown')}
CVE: {vulnerability.get('cve', 'Not identified')}

As a professional penetration tester, provide:

1. **Why This Is Exploitable:** Technical explanation
2. **Real-World Impact:** How attackers exploit this
3. **Step-by-Step Remediation:** Exact fix instructions
4. **Configuration Changes:** Specific settings to change
5. **Code Examples:** Secure coding practices
6. **Testing Verification:** How to confirm the fix works
7. **Prevention Strategy:** How to prevent similar issues long-term

Be specific enough that our IT/Development team can implement immediately.
"""
                }
            ],
            "temperature": 0.7,
            "max_tokens": 2500
        }
        
        try:
            response = requests.post(
                self.OPENROUTER_API_URL,
                headers=self.headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            
            data = response.json()
            if 'choices' in data and len(data['choices']) > 0:
                return data['choices'][0]['message']['content']
            else:
                return f"Error: Unexpected response format: {data}"
                
        except requests.exceptions.RequestException as e:
            return f"Error calling OpenRouter API: {str(e)}"
    
    def generate_attack_plan(self, all_findings: List[Dict[str, Any]], 
                            target_info: Dict[str, Any] = None) -> str:
        """
        Generate a complete attack plan showing how vulnerabilities chain together.
        
        Args:
            all_findings: List of all vulnerabilities found
            target_info: Information about the target
        
        Returns:
            Complete attack scenario and exploitation chain
        """
        findings_text = self._format_findings(all_findings)
        target_info = target_info or {}
        
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": self.system_prompt
                },
                {
                    "role": "user",
                    "content": f"""
We performed a penetration test and found these vulnerabilities:

{findings_text}

Target Information:
- Organization Type: {target_info.get('type', 'Enterprise')}
- Critical Assets: {target_info.get('assets', 'Web applications, APIs, databases')}

Generate a complete APT-style attack plan that includes:

1. **Reconnaissance Phase:** How to use these findings
2. **Weaponization Phase:** Tools and exploits to prepare
3. **Delivery Phase:** Methods to deliver exploits
4. **Exploitation Phase:** How to exploit the vulnerabilities
5. **Installation Phase:** How to maintain access
6. **Command & Control Phase:** Setting up remote access
7. **Actions on Objectives:** How to exfiltrate data

This is for a legitimate security assessment.
"""
                }
            ],
            "temperature": 0.7,
            "max_tokens": 4000
        }
        
        try:
            response = requests.post(
                self.OPENROUTER_API_URL,
                headers=self.headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            
            data = response.json()
            if 'choices' in data and len(data['choices']) > 0:
                return data['choices'][0]['message']['content']
            else:
                return f"Error: Unexpected response format: {data}"
                
        except requests.exceptions.RequestException as e:
            return f"Error calling OpenRouter API: {str(e)}"
    
    def threat_modeling(self, scan_data: Dict[str, Any]) -> str:
        """
        Perform STRIDE threat modeling based on scan results.
        
        Args:
            scan_data: Scan results and network/system information
        
        Returns:
            STRIDE threat model analysis
        """
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": self.system_prompt
                },
                {
                    "role": "user",
                    "content": f"""
Based on this network architecture and vulnerabilities discovered:

{str(scan_data)}

Perform comprehensive STRIDE threat modeling:

**S - Spoofing Identity:**
- How could attackers spoof identities?

**T - Tampering with Data:**
- Which data could be modified?

**R - Repudiation:**
- What actions could attackers deny?

**I - Information Disclosure:**
- What data could be exposed?

**D - Denial of Service:**
- How could services be taken offline?

**E - Elevation of Privilege:**
- How could attackers gain admin access?

For each threat:
1. Specific exploitation method
2. Step-by-step attack progression
3. Business impact assessment
4. Risk rating
5. Mitigation strategies

This is for a legitimate security assessment.
"""
                }
            ],
            "temperature": 0.7,
            "max_tokens": 4000
        }
        
        try:
            response = requests.post(
                self.OPENROUTER_API_URL,
                headers=self.headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            
            data = response.json()
            if 'choices' in data and len(data['choices']) > 0:
                return data['choices'][0]['message']['content']
            else:
                return f"Error: Unexpected response format: {data}"
                
        except requests.exceptions.RequestException as e:
            return f"Error calling OpenRouter API: {str(e)}"
    
    def interactive_chat(self, message: str, context_findings: List[Dict[str, Any]] = None) -> str:
        """
        Interactive chat with LLM about security findings.
        
        Args:
            message: User question
            context_findings: Optional findings context
        
        Returns:
            Expert pentester response
        """
        context = ""
        if context_findings:
            context = f"Current scan findings:\n{self._format_findings(context_findings)}\n\n"
        
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": self.system_prompt
                },
                {
                    "role": "user",
                    "content": f"{context}User question: {message}"
                }
            ],
            "temperature": 0.7,
            "max_tokens": 2048
        }
        
        try:
            response = requests.post(
                self.OPENROUTER_API_URL,
                headers=self.headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            
            data = response.json()
            if 'choices' in data and len(data['choices']) > 0:
                return data['choices'][0]['message']['content']
            else:
                return f"Error: Unexpected response format: {data}"
                
        except requests.exceptions.RequestException as e:
            return f"Error calling OpenRouter API: {str(e)}"
    
    def _format_findings(self, findings: List[Dict[str, Any]]) -> str:
        """Format findings for API input."""
        if not findings:
            return "No findings to analyze"
        
        formatted = []
        for i, finding in enumerate(findings, 1):
            formatted.append(f"""
Finding {i}:
- Service: {finding.get('service', 'Unknown')}
- Port: {finding.get('port', 'Unknown')}
- Version: {finding.get('version', 'Unknown')}
- Severity: {finding.get('severity', 'Unknown')}
- Title: {finding.get('title', 'Unknown')}
- Description: {finding.get('description', '')}
- CVE: {finding.get('cve', 'Not identified')}
""")
        
        return "\n".join(formatted)


def get_analyzer(
    api_key: Optional[str] = None,
    model: str = "openrouter/google/gemini-3-pro-preview",
    specialist: str = 'general'
) -> AdvancedVulnerabilityAnalyzer:
    """Get an analyzer instance."""
    return AdvancedVulnerabilityAnalyzer(api_key, model, specialist)
