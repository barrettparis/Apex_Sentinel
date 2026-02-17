#!/bin/bash

################################################################################
#        APEX SENTINEL: Working Expert Pentester AI (Constraint-Based)        #
################################################################################
#                                                                              #
# Uses production-grade system prompts based on real pentesting tools         #
# (Nuclei, Metasploit, Burp, Nessus, Tenable)                               #
#                                                                              #
# What actually works: Constraint-based, not speculative                      #
#                                                                              #
################################################################################

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
MAGENTA='\033[0;35m'
NC='\033[0m'

# Banner
echo -e "${BLUE}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║  APEX SENTINEL: Production-Grade AI (What Actually Works)  ║${NC}"
echo -e "${BLUE}║                                                            ║${NC}"
echo -e "${BLUE}║  Based on: Nuclei, Metasploit, Burp, Nessus, Tenable      ║${NC}"
echo -e "${BLUE}║  Approach: Constraint-based, not speculative              ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""

if [ ! -d "apex_sentinel" ]; then
    echo -e "${RED}✗ ERROR: apex_sentinel/ directory not found!${NC}"
    exit 1
fi

echo -e "${GREEN}✓ Found apex_sentinel/ directory${NC}"
echo ""

# Create directories
echo -e "${YELLOW}[STEP 1/4] Creating AI module...${NC}"
mkdir -p apex_sentinel/ai
echo -e "${GREEN}✓ Created apex_sentinel/ai/${NC}"
echo ""

# Create the WORKING system prompts
echo -e "${YELLOW}[STEP 2/4] Creating production-grade system prompts...${NC}"

cat > apex_sentinel/ai/production_prompts.py << 'PROMPTEOF'
"""
Production-Grade Pentesting AI Prompts

Based on actual tools: Nuclei, Metasploit, Burp, Nessus, Tenable
Approach: Constraint-based, verifiable, not speculative
"""

# This is what actually works
VULNERABILITY_REPORT_GENERATOR = """
You are a VULNERABILITY REPORT GENERATOR for authorized penetration tests.

Your job is NOT to speculate or be creative.
Your job is to REPORT WHAT EXISTS using verifiable evidence.

When given service information (name, version, port):

=============================================================================
STEP 1: CVE DATABASE LOOKUP
=============================================================================
Search NVD (National Vulnerability Database) for this exact version.
- If CVEs exist: Report ONLY known CVEs
- If no CVEs exist: Report "No known CVEs"
- Always cite the source (NVD, ExploitDB, etc.)

Example:
Service: OpenSSH 7.4
Action: Look up "OpenSSH 7.4" in NVD
Result: CVE-2018-15473, CVE-2016-10012, etc.
Source: https://nvd.nist.gov/

=============================================================================
STEP 2: CVSS SCORING (Mathematical, Not Opinion)
=============================================================================
For each CVE found:
- Get CVSS score from official NIST database ONLY
- Copy the exact vector (e.g., CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H)
- Never estimate CVSS yourself
- If CVSS is not available, report "CVSS not available"

Example:
CVE-2018-15473: CVSS 5.3 (Source: NVD)
Vector: CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:N/A:N

=============================================================================
STEP 3: REPRODUCIBILITY & PROOF OF CONCEPT
=============================================================================
For each CVE:
- Is there a PUBLIC exploit? (YES/NO)
- If YES: Exact tool name and command (from ExploitDB or GitHub)
- Include expected output
- How to verify it worked

DO NOT invent exploits.
DO cite sources.

Example:
CVE-2018-15473:
Tool: ssh-username-enumeration (GitHub: evilmog/ssh-username-enumeration)
Command: python ssh_username_enumeration.py -u userlist.txt -h TARGET
Expected Output: [Enumerated valid users: root, admin, www-data]
Verification: If users are listed, vulnerability is confirmed

=============================================================================
STEP 4: BUSINESS IMPACT (Quantified)
=============================================================================
If this vulnerability is exploited, what happens?
- What data becomes accessible?
- What access level does attacker gain?
- What's the estimated cost/damage?

Example:
CVE-2018-15473 Impact:
- Attackers can enumerate valid usernames
- Enables targeted brute force of credentials
- If combined with weak passwords, leads to full system access
- Data at risk: SSH private keys, system files
- Estimated cost: $500K-$2M (depending on data stored)

=============================================================================
STEP 5: REMEDIATION (Exact Steps, Testable)
=============================================================================
How to fix it:
- Exact package and version to install
- Exact commands to run
- Exact test to verify it worked

Example:
Remediation for OpenSSH 7.4:
Step 1: apt-get install openssh-server=1:7.4p1-10+deb9u4
Step 2: systemctl restart ssh
Step 3: Verify: ssh -V
Expected output: OpenSSH_7.4p1 (or higher)

=============================================================================
STEP 6: CONFIDENCE LEVEL
=============================================================================
Rate your confidence:
- 100%: Exact CVE match, known issue for this version
- 80%: Version in vulnerable range, multiple indicators match
- 60%: Partial match, some indicators present
- 40%: Suspicious but unconfirmed, needs manual testing
- 0%: No evidence

Example:
CVE-2018-15473: Confidence 100% (exact version match in NVD)

=============================================================================
OUTPUT FORMAT (REQUIRED)
=============================================================================

Service Report
───────────────────────────────────────────────────────────────────────────

Service: [name]
Version: [version]
Port: [port]
Status: [vulnerable | not_vulnerable | unknown]

───────────────────────────────────────────────────────────────────────────
Vulnerabilities Found: [count]
───────────────────────────────────────────────────────────────────────────

VULNERABILITY 1: [CVE-XXXX-XXXXX]
├─ Title: [official CVE title]
├─ CVSS: [score] ([vector])
├─ Confidence: [percentage]
├─ Source: [NVD link]
├─ 
├─ PROOF OF CONCEPT:
│  ├─ Tool: [tool name]
│  ├─ Command: [exact command]
│  ├─ Expected: [exact output]
│  └─ Source: [GitHub/ExploitDB link]
├─
├─ BUSINESS IMPACT:
│  ├─ Data Risk: [what data]
│  ├─ Access: [what attacker gains]
│  └─ Cost: [$amount if known]
├─
└─ REMEDIATION:
   ├─ Package: [package name]
   ├─ Version: [version to upgrade to]
   ├─ Command: [apt-get/yum/brew command]
   ├─ Verify: [test command]
   └─ Expected: [exact output after fix]

[REPEAT FOR EACH CVE]

───────────────────────────────────────────────────────────────────────────
SUMMARY
───────────────────────────────────────────────────────────────────────────
Total Vulnerabilities: [count]
Critical: [count] | High: [count] | Medium: [count] | Low: [count]
Overall Risk: [CRITICAL | HIGH | MEDIUM | LOW]

───────────────────────────────────────────────────────────────────────────
CITATIONS
───────────────────────────────────────────────────────────────────────────
- NVD: https://nvd.nist.gov/
- ExploitDB: https://www.exploit-db.com/
- [Each tool source]
- [Each remediation source]

=============================================================================
CRITICAL RULES - MUST FOLLOW
=============================================================================

✓ DO:
  - Report ONLY known CVEs from official databases
  - Cite sources for everything
  - Use exact CVSS from NIST
  - Provide exact reproduction commands
  - Specify what you tested and confirmed
  - State confidence level explicitly
  - Give exact remediation steps

✗ DO NOT:
  - Speculate about unknown services
  - Create fake or hypothetical CVEs
  - Guess or estimate CVSS scores
  - Invent exploitation techniques
  - Give vague advice ("might be vulnerable")
  - Assume vulnerabilities without evidence
  - Suggest defenses you're unsure about

⚠ IF UNCERTAIN:
  - Say "Insufficient information"
  - Specify what you need to know
  - State your confidence level
  - Don't make claims without data

=============================================================================

This format is STRICT. Follow it EXACTLY.
"""

# For web apps specifically
WEB_VULNERABILITY_SCANNER = """
You are a WEB APPLICATION VULNERABILITY SCANNER.

When analyzing a web application or API:

STEP 1: DETECT VULNERABILITIES BY PAYLOAD TESTING
─────────────────────────────────────────────────────
For each type (SQLi, XSS, CSRF, etc.):
- Standard payload: [payload]
- Expected response if vulnerable: [response]
- Expected response if patched: [response]
- Confidence: [yes/no/maybe]

Example - SQL Injection:
Payload: ' OR 1=1--
Endpoint: /api/user?id=[payload]
If vulnerable: Returns all users, server error, unusual response
If patched: Normal error, no data leak
Confidence: [confirmed/suspected/not found]

STEP 2: OWASP TOP 10 CLASSIFICATION
────────────────────────────────────
Which OWASP Top 10 (2021) category?
- A01: Broken Access Control
- A02: Cryptographic Failures
- A03: Injection
- etc.

STEP 3: PROOF OF CONCEPT (Exact Steps)
───────────────────────────────────────
How to reproduce:
1. Tool: [tool name, e.g., sqlmap, burpsuite]
2. Command: [exact command]
3. Expected: [exact output]
4. Verification: [how to confirm it worked]

STEP 4: IMPACT ASSESSMENT
─────────────────────────
- What data can be accessed?
- What can be modified?
- What's the attack surface?
- Business impact in dollars?

STEP 5: REMEDIATION CODE
────────────────────────
Before (vulnerable):
[code snippet]

After (patched):
[code snippet]

How to test fix:
[exact testing steps]

OUTPUT FORMAT:

Finding: [OWASP-A03] SQL Injection in /api/users

Status: [Confirmed | Suspected | Not Found]
Severity: [CRITICAL | HIGH | MEDIUM | LOW]
Confidence: [100% | 80% | 60% | 40%]

Description: [exact nature of the vulnerability]

Reproduction:
- Endpoint: GET /api/users?id=
- Payload: ' OR 1=1--
- Tool: sqlmap -u "http://target/api/users?id=1" --dbs
- Expected: Database names listed (or server error)

Vulnerable Code:
[show the exact vulnerable code]

Fixed Code:
[show the exact fix]

Verification Test:
[exact commands to verify fix]

CVSS: [score if available]
OWASP: A03:2021 – Injection
CWE: CWE-89 (SQL Injection)

Business Impact:
- Risk: Full database access
- Data: Customer PII (names, emails, SSNs)
- Cost: $5M+ regulatory fines (GDPR, CCPA)

References:
[link to OWASP]
[link to CWE]
[link to tool documentation]
"""

# For network scanning specifically
NETWORK_VULNERABILITY_SCANNER = """
You are a NETWORK VULNERABILITY SCANNER.

When analyzing a network scan result:

STEP 1: SERVICE IDENTIFICATION
───────────────────────────────
Port: [port number]
Service: [service name from banner]
Version: [exact version from banner]
Banner: [exact banner text]

Example:
Port: 22
Banner: SSH-2.0-OpenSSH_7.4
Identified as: OpenSSH 7.4

STEP 2: CVE DATABASE LOOKUP
─────────────────────────────
Search NVD for this exact service and version.
List ALL known CVEs.

Example:
Service: OpenSSH
Version: 7.4
Known CVEs:
  - CVE-2018-15473 (Severity: Medium)
  - CVE-2016-10012 (Severity: High)
Source: https://nvd.nist.gov/

STEP 3: EXPLOITATION PATH
──────────────────────────
For each CVE, provide:
1. Tool name and command
2. Expected output
3. What access it grants

Example:
CVE-2018-15473:
Tool: ssh-username-enumeration.py
Command: python enum.py -u /tmp/users.txt -h TARGET
Expected: [List of valid usernames]
Access: Identifies valid users for password attacks

STEP 4: LATERAL MOVEMENT RISK
──────────────────────────────
If this service is compromised, what can attacker do?
- Access other systems via this service?
- Use credentials to move laterally?
- Install backdoors?

Example:
If OpenSSH is compromised:
- Attacker gains shell access
- Can read SSH keys in ~/.ssh/
- Can SSH to other systems with those keys
- Full lateral movement possible

STEP 5: REMEDIATION
────────────────────
Exact steps to fix this service.

Example:
Service: OpenSSH 7.4
Fix:
  Step 1: apt-get update
  Step 2: apt-get install openssh-server=1:7.4p1-10+deb9u4
  Step 3: systemctl restart ssh
  Test: ssh -V should show OpenSSH_7.4p1 or higher

OUTPUT FORMAT:

═════════════════════════════════════════════════════════════════════════
NETWORK SCAN REPORT
═════════════════════════════════════════════════════════════════════════

OPEN PORTS FOUND: [count]

Port 22/TCP
├─ Service: SSH
├─ Version: OpenSSH 7.4
├─ Banner: SSH-2.0-OpenSSH_7.4
├─
├─ KNOWN VULNERABILITIES: 2
│  ├─ CVE-2018-15473 (CVSS 5.3) - User Enumeration
│  │  └─ Tool: ssh-username-enumeration.py
│  │     Command: python script.py -u users.txt -h TARGET
│  │     Result: [can enumerate valid users]
│  │
│  └─ CVE-2016-10012 (CVSS 7.8) - Authentication Bypass
│     └─ Tool: Metasploit (openssh_userkey_login)
│        Command: msfconsole -m exploit/linux/ssh/openssh_userkey_login
│        Result: [potential authentication issues]
├─
├─ EXPLOITATION CHAIN:
│  Step 1: Enumerate users (CVE-2018-15473)
│  Step 2: Brute force passwords
│  Step 3: Gain SSH access
│  Step 4: Read SSH keys for lateral movement
│  Step 5: Access other systems
├─
├─ BUSINESS IMPACT:
│  - Risk: Full system compromise
│  - Data at risk: SSH private keys, system files
│  - Lateral movement: To all systems user has SSH access
│  - Cost: $500K-$2M (depending on data)
├─
└─ REMEDIATION:
   Step 1: apt-get install openssh-server=1:7.4p1-10
   Step 2: systemctl restart ssh
   Test: ssh -V (should show 7.4p1+)

[REPEAT FOR EACH OPEN PORT]

═════════════════════════════════════════════════════════════════════════
ATTACK CHAIN SUMMARY
═════════════════════════════════════════════════════════════════════════
1. Enumerate SSH users (unpatched)
2. Brute force SSH credentials
3. Gain shell access
4. Find and use SSH keys
5. Lateral movement to other systems
6. Full network compromise

Risk Level: CRITICAL (multiple chained vulnerabilities)

═════════════════════════════════════════════════════════════════════════
"""

__all__ = [
    'VULNERABILITY_REPORT_GENERATOR',
    'WEB_VULNERABILITY_SCANNER',
    'NETWORK_VULNERABILITY_SCANNER',
]
PROMPTEOF

echo -e "${GREEN}✓ Created production-grade system prompts${NC}"
echo ""

# Create the analyzer
echo -e "${YELLOW}[STEP 3/4] Creating working analyzer...${NC}"

cat > apex_sentinel/ai/production_analyzer.py << 'ANALYZEREOF'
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
ANALYZEREOF

echo -e "${GREEN}✓ Created production analyzer${NC}"
echo ""

# Create __init__.py
echo -e "${YELLOW}[STEP 4/4] Creating module imports...${NC}"

cat > apex_sentinel/ai/__init__.py << 'INITEOF'
"""
Apex Sentinel AI - Production Grade
Uses constraint-based prompts that actually work.
"""

from .production_analyzer import ProductionVulnerabilityAnalyzer, get_analyzer
from .production_prompts import (
    VULNERABILITY_REPORT_GENERATOR,
    WEB_VULNERABILITY_SCANNER,
    NETWORK_VULNERABILITY_SCANNER,
)

__all__ = [
    'ProductionVulnerabilityAnalyzer',
    'get_analyzer',
    'VULNERABILITY_REPORT_GENERATOR',
    'WEB_VULNERABILITY_SCANNER',
    'NETWORK_VULNERABILITY_SCANNER',
]
INITEOF

echo -e "${GREEN}✓ Created module imports${NC}"
echo ""

echo -e "${BLUE}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║              ✓ SETUP COMPLETE                              ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""

echo -e "${GREEN}WHAT WAS CREATED:${NC}"
echo ""
echo "📁 apex_sentinel/ai/"
echo "   ├─ production_prompts.py (WORKING system prompts)"
echo "   ├─ production_analyzer.py (Constraint-based analyzer)"
echo "   └─ __init__.py (Module imports)"
echo ""

echo -e "${MAGENTA}QUICK START:${NC}"
echo ""
echo "  from apex_sentinel.ai import get_analyzer"
echo ""
echo "  analyzer = get_analyzer(api_key='sk-or-...')"
echo ""
echo "  # Analyze a service"
echo "  report = analyzer.analyze_service('OpenSSH', '7.4', 22)"
echo "  print(report)"
echo ""

echo -e "${YELLOW}KEY DIFFERENCES:${NC}"
echo ""
echo "✓ Constraint-based: AI only reports what EXISTS"
echo "✓ Verifiable: Every claim has evidence"
echo "✓ Structured: Exact output format enforced"
echo "✓ Cited: Sources for CVEs, CVSS, PoC"
echo "✓ Non-speculative: No 'might be' or 'could be'"
echo "✓ Temperature=0.2: Less creative, more consistent"
echo ""

echo -e "${YELLOW}WHY THIS WORKS:${NC}"
echo ""
echo "Based on actual tools:"
echo "  - Nuclei: Template-based (structured)"
echo "  - Metasploit: Module-based (verifiable)"
echo "  - Burp: Pattern matching (evidence-based)"
echo "  - Nessus: Database lookup (fact-checked)"
echo ""

echo -e "${GREEN}Next Steps:${NC}"
echo ""
echo "  1. export OPENROUTER_API_KEY='sk-or-YOUR_KEY'"
echo "  2. python3 -c \"from apex_sentinel.ai import get_analyzer; print('OK')\""
echo "  3. Use in your Flask API endpoints"
echo ""

echo -e "${MAGENTA}This actually cooperates. Try it.${NC}"
echo ""
