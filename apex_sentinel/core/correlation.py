from typing import List, Dict, Any

class FindingCorrelator:
    """
    Correlates findings across all agents to identify:
    - Exploitation chains
    - Risk escalation paths
    - Actionable vulnerabilities
    """
    
    def __init__(self):
        self.findings: List[Dict] = []
    
    def add_finding(self, phase: str, finding: Dict):
        """Add a finding with phase metadata"""
        # Create a copy to avoid modifying the original if it's used elsewhere
        enriched_finding = finding.copy()
        enriched_finding['discovered_in'] = phase
        self.findings.append(enriched_finding)
    
    def find_chains(self) -> List[Dict]:
        """Find vulnerability chains"""
        chains = []
        
        # Helper to check finding types safely
        def has_type(f, keyword):
            return keyword.lower() in str(f.get('type', '')).lower() or \
                   keyword.lower() in str(f.get('title', '')).lower()

        # Chain 1: SQLi → Database Access → Data Breach
        sqli_vulns = [f for f in self.findings if has_type(f, 'SQL Injection')]
        db_access = [f for f in self.findings if has_type(f, 'Database') or has_type(f, 'Exposed File')]
        
        if sqli_vulns:
            chains.append({
                'type': 'SQLi → Potential Data Breach',
                'severity': 'CRITICAL',
                'vulns': [sqli_vulns[0]],
                'exploit_steps': [
                    'Use SQL injection to extract database contents',
                    'Dump customer data',
                    'Export to external server'
                ]
            })
        
        # Chain 2: XSS → Session Hijacking → Account Takeover
        xss_vulns = [f for f in self.findings if has_type(f, 'XSS')]
        weak_session = [f for f in self.findings if has_type(f, 'Session') or has_type(f, 'Cookie')]
        
        if xss_vulns:
            chains.append({
                'type': 'XSS → Session Hijacking',
                'severity': 'HIGH',
                'vulns': [xss_vulns[0]],
                'exploit_steps': [
                    'Inject XSS payload',
                    'Steal session cookie',
                    'Hijack user account'
                ]
            })
            
        # Chain 3: Default Creds → Admin Access
        default_creds = [f for f in self.findings if has_type(f, 'Default Credentials')]
        if default_creds:
             chains.append({
                'type': 'Default Credentials → Full System Compromise',
                'severity': 'CRITICAL',
                'vulns': [default_creds[0]],
                'exploit_steps': [
                    'Log in with default credentials',
                    'Access administrative panel',
                    'Upload malicious shell',
                    'Execute arbitrary code'
                ]
            })
        
        return chains
    
    def calculate_real_risk(self) -> Dict:
        """Calculate actual exploitability risk, not just CVSS"""
        
        def has_type_in_list(keyword):
            return any(keyword.lower() in str(f.get('type', '')).lower() or 
                       keyword.lower() in str(f.get('title', '')).lower() 
                       for f in self.findings)

        risk_factors = {
            'has_rce': has_type_in_list('RCE') or has_type_in_list('Remote Code'),
            'has_auth_bypass': has_type_in_list('Auth') or has_type_in_list('Login'),
            'has_data_access': has_type_in_list('Data') or has_type_in_list('SQL'),
            'has_escalation': has_type_in_list('Escalation') or has_type_in_list('Privilege'),
            'exploitation_chains': len(self.find_chains()) > 0
        }
        
        # Calculate actual risk score (0-100)
        real_risk = 0
        if risk_factors['has_rce']:
            real_risk += 50  # Full system compromise
        if risk_factors['has_auth_bypass']:
            real_risk += 30  # Account takeover
        if risk_factors['has_data_access']:
            real_risk += 40  # Data breach
        if risk_factors['has_escalation']:
            real_risk += 20  # Privilege escalation
        if risk_factors['exploitation_chains']:
            real_risk += 30  # Multiple vulnerabilities working together
        
        # Cap at 100
        return {
            'risk_score': min(real_risk, 100),
            'risk_factors': risk_factors,
            'chains': self.find_chains()
        }
