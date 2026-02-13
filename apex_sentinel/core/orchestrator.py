import asyncio
import logging
import json
from datetime import datetime
from typing import AsyncGenerator, Dict, Any, List

# Import Agents (Assuming these will be created in apex_sentinel/agents/)
from apex_sentinel.agents.recon import ReconnaissanceAgent
from apex_sentinel.agents.auth import AuthenticationAgent
from apex_sentinel.agents.web import WebVulnerabilityAgent
from apex_sentinel.agents.network import NetworkScanAgent
from apex_sentinel.agents.exfil import DataExfiltrationAgent
from apex_sentinel.agents.privesc import PrivilegeEscalationAgent

logger = logging.getLogger(__name__)

class PentestOrchestrator:
    """
    Master orchestrator that coordinates all agents for a full automated pentest.
    Follows the architecture: Recon -> Auth -> Web -> Network -> (Access?) -> Exfil -> PrivEsc
    """
    
    def __init__(self, target: str):
        self.target = target
        self.all_findings = []
        self.access_creds = {} # To store credentials if found
        self.shell_access = False # Flag for RCE

    async def execute_full_pentest(self) -> AsyncGenerator[Dict[str, Any], None]:
        """Run full automated pentest and yield real-time events"""
        
        # --- Phase 1: Reconnaissance ---
        yield {"type": "log", "level": "INFO", "message": "[1/6] Launching Reconnaissance Agent..."}
        yield {"type": "progress", "phase": "Reconnaissance", "percent": 10}
        
        recon_agent = ReconnaissanceAgent(self.target)
        recon_results = await recon_agent.execute()
        self.all_findings.append(recon_results)
        
        # Yield full phase data for reporting
        yield {"type": "phase_data", "phase": "reconnaissance", "data": recon_results}
        
        # Report Recon Findings
        if 'results' in recon_results:
            # Nmap results
            nmap_res = next((r for r in recon_results['results'] if r.get('type') == 'nmap'), None)
            if nmap_res and 'ports' in nmap_res:
                port_count = len(nmap_res['ports'])
                # Update Dashboard Counter
                yield {"type": "stat", "key": "ports", "value": port_count}
                
                for port in nmap_res['ports']:
                    yield {"type": "log", "level": "SUCCESS", "message": f"Open Port: {port['port']}/{port['service']}"}
            
            # Subdomains
            sub_res = next((r for r in recon_results['results'] if r.get('type') == 'subdomains'), None)
            if sub_res and 'domains' in sub_res:
                yield {"type": "log", "level": "INFO", "message": f"Found {len(sub_res['domains'])} subdomains"}
            
            # Exposed files
            files_res = next((r for r in recon_results['results'] if r.get('type') == 'exposed_files'), None)
            if files_res and 'findings' in files_res:
                for f in files_res['findings']:
                    yield {"type": "finding", "data": {
                        "title": f"Exposed File: {f['file']}", 
                        "severity": f['severity'], 
                        "location": f['url'],
                        "description": "Sensitive file found during reconnaissance."
                    }}

        if not recon_results.get('ready_for_next_phase'):
            yield {"type": "log", "level": "ERROR", "message": "Reconnaissance failed to find target. Aborting."}
            return

        # --- Phase 2: Authentication ---
        yield {"type": "log", "level": "INFO", "message": "[2/6] Launching Authentication Agent..."}
        yield {"type": "progress", "phase": "Authentication", "percent": 30}
        
        auth_agent = AuthenticationAgent(self.target, recon_results)
        auth_results = await auth_agent.execute()
        self.all_findings.append(auth_results)
        yield {"type": "phase_data", "phase": "authentication", "data": auth_results}
        
        for finding in auth_results.get('findings', []):
            yield {"type": "finding", "data": {
                "title": finding['type'], 
                "severity": finding['severity'], 
                "location": "/login",
                "description": f"Auth Issue: {finding.get('payload') or finding.get('username')}"
            }}
            # Check if we gained credentials
            if finding.get('confirmed') and 'username' in finding:
                self.access_creds = finding
                yield {"type": "log", "level": "SUCCESS", "message": f"Credentials Acquired: {finding['username']}"}

        # --- Phase 3: Web Vulnerabilities ---
        yield {"type": "log", "level": "INFO", "message": "[3/6] Launching Web Vulnerability Agent..."}
        yield {"type": "progress", "phase": "Web Vulns", "percent": 50}
        
        web_agent = WebVulnerabilityAgent(self.target, recon_results)
        web_results = await web_agent.execute()
        self.all_findings.append(web_results)
        yield {"type": "phase_data", "phase": "web_vulnerabilities", "data": web_results}
        
        for finding in web_results.get('findings', []):
            yield {"type": "finding", "data": {
                "title": finding['type'], 
                "severity": finding['severity'], 
                "location": finding.get('endpoint') or finding.get('parameter'),
                "description": f"Payload: {finding.get('payload')}"
            }}
            if finding['type'] == 'Remote Code Execution':
                self.shell_access = True

        # --- Phase 4: Network Scanning ---
        yield {"type": "log", "level": "INFO", "message": "[4/6] Launching Deep Network Scan..."}
        yield {"type": "progress", "phase": "Network Scan", "percent": 70}
        
        network_agent = NetworkScanAgent(self.target)
        network_results = await network_agent.execute()
        self.all_findings.append(network_results)
        yield {"type": "phase_data", "phase": "network_scan", "data": network_results}

        # --- Phase 5: Data Exfiltration (Conditional) ---
        if self.has_access():
            yield {"type": "log", "level": "WARNING", "message": "[5/6] Access Confirmed. Starting Data Exfiltration Agent..."}
            yield {"type": "progress", "phase": "Exfiltration", "percent": 85}
            
            exfil_agent = DataExfiltrationAgent(self.access_creds)
            exfil_results = await exfil_agent.execute()
            self.all_findings.append(exfil_results)
            yield {"type": "phase_data", "phase": "exfiltration", "data": exfil_results}
            
            for finding in exfil_results.get('findings', []):
                yield {"type": "log", "level": "WARNING", "message": f"Exfiltration: {finding.get('details')}"}
        else:
            yield {"type": "log", "level": "INFO", "message": "[5/6] No valid credentials found. Skipping Exfiltration."}

        # --- Phase 6: Privilege Escalation (Conditional) ---
        if self.has_shell_access():
            yield {"type": "log", "level": "WARNING", "message": "[6/6] RCE Confirmed. Attempting Privilege Escalation..."}
            yield {"type": "progress", "phase": "PrivEsc", "percent": 95}
            
            priv_agent = PrivilegeEscalationAgent(self.shell_access)
            priv_results = await priv_agent.execute()
            self.all_findings.append(priv_results)
            yield {"type": "phase_data", "phase": "privilege_escalation", "data": priv_results}
            
            for finding in priv_results.get('findings', []):
                yield {"type": "finding", "data": {
                    "title": "Privilege Escalation Vector",
                    "severity": "CRITICAL",
                    "location": "System",
                    "description": finding.get('details')
                }}
        else:
            yield {"type": "log", "level": "INFO", "message": "[6/6] No shell access. Skipping Privilege Escalation."}

        # --- Final Report ---
        yield {"type": "progress", "phase": "Complete", "percent": 100}
        yield {"type": "log", "level": "SUCCESS", "message": "Multi-Agent Pentest Complete. Generating Report..."}
        
        report = self.generate_report()
        # In a real app, you might save this to disk or DB here
        # yield {"type": "report", "data": report} 

    def has_access(self):
        """Check if any agent gained access"""
        return bool(self.access_creds)
    
    def has_shell_access(self):
        """Check if RCE was achieved"""
        return self.shell_access
    
    def generate_report(self):
        """Generate final penetration test report"""
        return {
            'target': self.target,
            'scan_date': datetime.now().isoformat(),
            'phases': self.all_findings,
            'summary': {
                'total_vulnerabilities': sum(
                    len(p.get('findings', [])) for p in self.all_findings if 'findings' in p
                ),
                'critical_count': sum(
                    len([f for f in p.get('findings', []) if f.get('severity') == 'CRITICAL'])
                    for p in self.all_findings if 'findings' in p
                )
            }
        }
