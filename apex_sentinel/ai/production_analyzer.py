"""
Production-Grade Vulnerability Analyzer

Uses constraint-based prompts that actually work.
"""

import os
import requests
from typing import Optional, Dict, Any, List

from .production_prompts import (
    VULNERABILITY_REPORT_GENERATOR,
    WEB_VULNERABILITY_SCANNER,
    NETWORK_VULNERABILITY_SCANNER,
)


class ProductionVulnerabilityAnalyzer:
    """Works with OpenRouter, uses prompts that actually cooperate."""
    
    PROMPTS = {
        'general': VULNERABILITY_REPORT_GENERATOR,
        'web': WEB_VULNERABILITY_SCANNER,
        'network': NETWORK_VULNERABILITY_SCANNER,
    }
    
    def __init__(self, api_key: Optional[str] = None, model: str = "openrouter/google/gemini-3-pro-preview"):
        api_key = api_key or os.getenv('OPENROUTER_API_KEY')
        if not api_key:
            raise ValueError("Set OPENROUTER_API_KEY environment variable or pass api_key parameter")
        
        self.api_key = api_key
        self.model = model
        self.url = "https://openrouter.ai/api/v1/chat/completions"
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": "https://apex-sentinel.local",
            "X-Title": "Apex Sentinel",
            "Content-Type": "application/json"
        }
    
    def analyze(self, service_info: str, scanner_type: str = 'general') -> str:
        """
        Analyze vulnerability using production-grade prompt.
        
        Args:
            service_info: Service details (e.g., "Service: OpenSSH, Version: 7.4, Port: 22")
            scanner_type: 'general', 'web', or 'network'
        
        Returns:
            Professional vulnerability report
        """
        system_prompt = self.PROMPTS.get(scanner_type, VULNERABILITY_REPORT_GENERATOR)
        
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": service_info}
            ],
            "temperature": 0.2,  # Lower = more consistent, less creative (better for this task)
            "max_tokens": 3000
        }
        
        try:
            response = requests.post(self.url, headers=self.headers, json=payload, timeout=60)
            response.raise_for_status()
            data = response.json()
            
            if 'choices' in data and len(data['choices']) > 0:
                return data['choices'][0]['message']['content']
            return f"Error: {data}"
        except Exception as e:
            return f"Error: {str(e)}"
    
    def analyze_nmap_results(self, nmap_output: str) -> str:
        """Analyze nmap scan results."""
        prompt = f"""
Analyze this nmap scan output and identify vulnerabilities:

{nmap_output}

Follow the NETWORK_VULNERABILITY_SCANNER format.
List each open port, service version, known CVEs, and remediation.
"""
        return self.analyze(prompt, 'network')
    
    def analyze_web_app(self, app_info: str) -> str:
        """Analyze web application for vulnerabilities."""
        prompt = f"""
Analyze this web application for vulnerabilities:

{app_info}

Follow the WEB_VULNERABILITY_SCANNER format.
Identify OWASP Top 10 issues and provide PoC.
"""
        return self.analyze(prompt, 'web')
    
    def analyze_service(self, service: str, version: str, port: int) -> str:
        """Analyze a specific service version."""
        prompt = f"""
Service Analysis Request:

Service: {service}
Version: {version}
Port: {port}

Follow the VULNERABILITY_REPORT_GENERATOR format.
Look up known CVEs, provide PoC, and remediation steps.
"""
        return self.analyze(prompt, 'general')


def get_analyzer(api_key: Optional[str] = None) -> ProductionVulnerabilityAnalyzer:
    """Get production analyzer instance."""
    return ProductionVulnerabilityAnalyzer(api_key)
