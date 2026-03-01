import asyncio
import logging
import operator
from datetime import datetime
from typing import Annotated, TypedDict, List, Dict, Any, AsyncGenerator, Union

from langgraph.graph import StateGraph, END

# Import Agents
from apex_sentinel.agents.recon import ReconnaissanceAgent
from apex_sentinel.agents.auth import AuthenticationAgent
from apex_sentinel.agents.web import WebVulnerabilityAgent
from apex_sentinel.agents.network import NetworkScanAgent
from apex_sentinel.agents.exfil import DataExfiltrationAgent
from apex_sentinel.agents.privesc import PrivilegeEscalationAgent
from apex_sentinel.agents.game_exploit import GameExploitationAgent

# Import Tool Executor & Correlator
from apex_sentinel.tools.executor import ToolExecutor
from apex_sentinel.core.correlation import FindingCorrelator

logger = logging.getLogger(__name__)

# --- State Definition ---
class ScanState(TypedDict):
    target: str
    mission_id: str
    
    # Data collected across phases
    recon_data: Dict[str, Any]
    auth_data: Dict[str, Any]
    web_data: Dict[str, Any]
    network_data: Dict[str, Any]
    research_data: Dict[str, Any]
    exfil_data: Dict[str, Any]
    privesc_data: Dict[str, Any]
    game_data: Dict[str, Any]
    
    # Critical Context
    creds: Dict[str, Any]
    shell_access: bool
    
    # Accumulators (using operator.add to append lists)
    findings: Annotated[List[Dict[str, Any]], operator.add]
    logs: Annotated[List[Dict[str, Any]], operator.add]
    
    # Execution tracking
    current_phase: str
    progress: int
    
    # Final Analysis
    risk_analysis: Dict[str, Any]

class PentestOrchestrator:
    """
    Orchestrates the multi-agent penetration test using LangGraph.
    Manages state transitions and data flow between agents.
    """
    
    def __init__(self, target: str, custom_plan: str = None):
        self.target = target
        self.custom_plan = custom_plan
        self.graph = self._build_graph()
        self.executor = ToolExecutor() # Initialize tool executor
        self.correlator = FindingCorrelator() # Initialize correlator

    def _build_graph(self):
        """Construct the StateGraph workflow"""
        workflow = StateGraph(ScanState)

        # Add Nodes
        workflow.add_node("planning", self.planning_step)
        workflow.add_node("reconnaissance", self.recon_step)
        workflow.add_node("authentication", self.auth_step)
        workflow.add_node("web_scanning", self.web_step)
        workflow.add_node("network_scan", self.network_step)
        workflow.add_node("research", self.research_step)
        workflow.add_node("exfiltration", self.exfil_step)
        workflow.add_node("privilege_escalation", self.privesc_step)
        workflow.add_node("game_exploitation", self.game_exploit_step)
        workflow.add_node("reporting", self.report_step)

        # Define Edges (Workflow)
        workflow.set_entry_point("planning")
        workflow.add_edge("planning", "reconnaissance")
        workflow.add_edge("reconnaissance", "authentication")
        workflow.add_edge("authentication", "web_scanning")
        
        # Conditional Logic: Check for Game API
        workflow.add_conditional_edges(
            "web_scanning",
            self.check_game_condition,
            {
                "is_game": "game_exploitation",
                "standard": "network_scan"
            }
        )
        workflow.add_edge("game_exploitation", "network_scan")
        workflow.add_edge("network_scan", "research")
        
        # Conditional Logic: Only proceed to exploitation phases if access was gained
        workflow.add_conditional_edges(
            "research",
            self.check_access_condition,
            {
                "access_gained": "exfiltration",
                "no_access": "reporting"
            }
        )
        
        workflow.add_edge("exfiltration", "privilege_escalation")
        workflow.add_edge("privilege_escalation", "reporting")
        workflow.add_edge("reporting", END)

        return workflow.compile()

    # --- Node Implementations ---

    async def planning_step(self, state: ScanState) -> Dict:
        """Phase 0: Planning using AI to interpret mission objectives"""
        from apex_sentinel.api.server import ai_service
        import re
        import json
        
        plan_text = self.custom_plan or "Standard Assessment"
        prompt = (
            f"Mission Objective: {plan_text}\n"
            "As a lead penetrator, determine if this mission requires specific tool focus. "
            "Return a JSON object with keys: 'focus' (list of tags like 'web', 'auth', 'network'), "
            "'priority_ports' (list of ints), 'risk_level' (1-10)."
        )
        
        logs = [{"type": "log", "level": "INFO", "message": f"Analyzing Objective: {plan_text}"}]
        
        try:
            ai_plan = await ai_service.get_response(prompt)
            # Robust cleanup
            clean_plan = re.sub(r'```json|```', '', ai_plan).strip()
            # Remove any text before the first { and after the last }
            start = clean_plan.find('{')
            end = clean_plan.rfind('}') + 1
            if start != -1 and end != -1:
                clean_plan = clean_plan[start:end]
            
            plan_data = json.loads(clean_plan)
            logs.append({"type": "log", "level": "SUCCESS", "message": f"AI Strategy: Focusing on {', '.join(plan_data.get('focus', []))}"})
        except Exception as e:
            logger.warning(f"AI Planning failed: {e}")
            logs.append({"type": "log", "level": "INFO", "message": "Using standard assessment profile (AI plan fallback)."})

        return {"logs": logs, "current_phase": "planning", "progress": 5}

    async def recon_step(self, state: ScanState) -> Dict:
        """Phase 1: Reconnaissance"""
        log_msg = {"type": "log", "level": "INFO", "message": "[1/6] Starting Reconnaissance Agent..."}
        
        # Use ReconnaissanceAgent which now uses real tools via registry/executor
        agent = ReconnaissanceAgent(state["target"], self.executor)
        result = await agent.execute()
        
        # Extract findings for global list
        new_findings = []
        logs = [log_msg]

        if 'results' in result:
            # Log RAW output for visibility
            for res in result['results']:
                if 'raw_output' in res:
                    logs.append({"type": "log", "level": "TERM", "message": res['raw_output']})

            # Parse Nmap findings
            nmap_res = next((r for r in result['results'] if r.get('type') == 'nmap'), None)
            if nmap_res and 'ports' in nmap_res:
                for port in nmap_res['ports']:
                    f = {
                        "title": f"Open Port {port['port']}/{port['service']}",
                        "severity": "INFO",
                        "description": f"Port {port['port']} is open running {port['service']}",
                        "location": f"{state['target']}:{port['port']}",
                        "tool": "nmap"
                    }
                    new_findings.append(f)
                    self.correlator.add_finding("reconnaissance", f)
            
            # Parse Exposed Files
            files_res = next((r for r in result['results'] if r.get('type') == 'exposed_files'), None)
            if files_res and 'findings' in files_res:
                for f in files_res['findings']:
                    finding = {
                        "title": f"Exposed File: {f['file']}",
                        "severity": f['severity'],
                        "description": "Sensitive file found accessible via HTTP",
                        "location": f['url'],
                        "tool": "recon"
                    }
                    new_findings.append(finding)
                    self.correlator.add_finding("reconnaissance", finding)

        logs.append({"type": "log", "level": "SUCCESS", "message": "Reconnaissance complete."})

        return {
            "recon_data": result,
            "findings": new_findings,
            "logs": logs,
            "current_phase": "reconnaissance",
            "progress": 15
        }

    async def auth_step(self, state: ScanState) -> Dict:
        """Phase 2: Authentication"""
        log_msg = {"type": "log", "level": "INFO", "message": "[2/6] Starting Authentication Agent..."}
        logs = [log_msg]
        
        agent = AuthenticationAgent(state["target"], state.get("recon_data", {}))
        result = await agent.execute()
        
        new_findings = []
        creds = {}
        
        # 1. Process Agent Findings
        for f in result.get("findings", []):
            finding = {
                "title": f.get("type", "Auth Issue"),
                "severity": f.get("severity", "MEDIUM"),
                "description": f"Authentication vulnerability found: {f.get('payload') or f.get('username')}",
                "location": "/login",
                "tool": "auth_agent"
            }
            new_findings.append(finding)
            self.correlator.add_finding("authentication", finding)
            
            # Capture credentials if found
            if f.get("confirmed") and "username" in f:
                creds = {"username": f["username"], "password": f.get("password"), "target_url": f"http://{state['target']}"}

        # 2. Enhanced Tool Usage: Hydra
        # Check recon data for brute-forceable services
        recon_res = state.get("recon_data", {}).get("results", [])
        nmap_res = next((r for r in recon_res if r.get('type') == 'nmap'), None)
        
        if nmap_res and 'ports' in nmap_res:
            for p in nmap_res['ports']:
                service = p.get('service', '').lower()
                port = p.get('port')
                if service in ['ssh', 'ftp', 'telnet', 'mysql', 'postgresql']:
                    logs.append({"type": "log", "level": "INFO", "message": f"Attempting Hydra brute-force on {service}:{port}..."})
                    found_creds = await self.executor.run_hydra(state["target"], service, port)
                    
                    if found_creds:
                        for c in found_creds:
                            logs.append({"type": "log", "level": "SUCCESS", "message": f"Hydra cracked {service}: {c['username']}:{c['password']}"})
                            creds.update(c)
                            f = {
                                "title": f"Weak Credentials ({service})",
                                "severity": "CRITICAL",
                                "description": f"Default/Weak credentials found: {c['username']}/{c['password']}",
                                "location": f"{state['target']}:{port}",
                                "tool": "hydra"
                            }
                            new_findings.append(f)
                            self.correlator.add_finding("authentication", f)

        return {
            "auth_data": result,
            "findings": new_findings,
            "creds": creds,
            "logs": logs,
            "current_phase": "authentication",
            "progress": 35
        }

    async def web_step(self, state: ScanState) -> Dict:
        """Phase 3: Web Vulnerabilities"""
        log_msg = {"type": "log", "level": "INFO", "message": "[3/6] Starting Web Vulnerability Agent..."}
        logs = [log_msg]
        
        agent = WebVulnerabilityAgent(state["target"], state.get("recon_data", {}), self.executor)
        result = await agent.execute()
        
        new_findings = []
        shell_access = False
        
        # 1. Process Agent Findings
        for f in result.get("findings", []):
            # Map detector findings to standard format
            finding = {
                "title": f.get("title", f.get("type", "Web Vuln")),
                "severity": f.get("severity", "MEDIUM"),
                "description": f.get("description", "Web vulnerability detected"),
                "location": f.get("location", state["target"]),
                "cve": f.get("cve"),
                "tool": f.get("tool", "web_agent")
            }
            new_findings.append(finding)
            self.correlator.add_finding("web_scanning", finding)
            
            # Check for RCE
            if "Remote Code Execution" in f.get("type", "") or "RCE" in f.get("title", ""):
                shell_access = True

        # 2. Enhanced Tool Usage: Gobuster & SQLMap
        # Determine if target is web-accessible
        is_web = False
        recon_res = state.get("recon_data", {}).get("results", [])
        nmap_res = next((r for r in recon_res if r.get('type') == 'nmap'), None)
        if nmap_res:
            for p in nmap_res.get('ports', []):
                if p['port'] in [80, 443, 8080, 8443]:
                    is_web = True
                    break
        
        if is_web or state["target"].startswith("http"):
            target_url = state["target"] if state["target"].startswith("http") else f"http://{state['target']}"
            
            # Run Gobuster
            logs.append({"type": "log", "level": "INFO", "message": "Running Gobuster directory enumeration..."})
            dirs = await self.executor.run_gobuster(target_url)
            if dirs:
                logs.append({"type": "log", "level": "SUCCESS", "message": f"Gobuster found {len(dirs)} paths."})
                for d in dirs:
                    # Simple heuristic to find interesting paths
                    if any(x in d for x in ['admin', 'login', 'config', 'db', 'backup']):
                        f = {
                            "title": "Sensitive Directory Found",
                            "severity": "LOW",
                            "description": f"Potentially sensitive path: {d}",
                            "location": d,
                            "tool": "gobuster"
                        }
                        new_findings.append(f)
                        self.correlator.add_finding("web_scanning", f)

            # Run SQLMap if parameters detected in findings or recon
            # (Simplification: Run on base URL if it looks dynamic, or rely on agent findings to trigger)
            # Here we'll just run it if we found a login or php file in gobuster results
            potential_sqli = [d for d in dirs if ".php?" in d or "id=" in d]
            if potential_sqli:
                logs.append({"type": "log", "level": "INFO", "message": "Potential SQLi targets found. Running SQLMap..."})
                for url_part in potential_sqli[:3]: # Limit to first 3 to save time
                    full_url = url_part if url_part.startswith("http") else f"{target_url}/{url_part.lstrip('/')}"
                    sqli_res = await self.executor.run_sqlmap(full_url)
                    if sqli_res.get("stdout") and "identified the following injection point" in sqli_res["stdout"]:
                         f = {
                            "title": "SQL Injection Confirmed",
                            "severity": "CRITICAL",
                            "description": "SQLMap confirmed injection point.",
                            "location": full_url,
                            "tool": "sqlmap"
                        }
                         new_findings.append(f)
                         self.correlator.add_finding("web_scanning", f)

        return {
            "web_data": result,
            "findings": new_findings,
            "shell_access": shell_access,
            "logs": logs,
            "current_phase": "web_vulnerabilities",
            "progress": 55
        }

    def check_game_condition(self, state: ScanState) -> str:
        """Check if target appears to be a game server"""
        # Check planning tags
        if self.custom_plan and "game" in self.custom_plan.lower():
            return "is_game"
            
        # Check recon findings for game keywords
        findings_str = str(state.get("findings", [])).lower()
        if any(x in findings_str for x in ["unity", "webgl", "playfab", "photon", "game api", "leaderboard"]):
            return "is_game"
            
        return "standard"

    async def game_exploit_step(self, state: ScanState) -> Dict:
        """Phase 3.5: Game API Manipulation"""
        log_msg = {"type": "log", "level": "WARNING", "message": "[Game] Analyzing Play-to-Earn Logic..."}
        
        # Extract potential endpoints from web_data
        endpoints = []
        web_data = state.get("web_data", {})
        if "findings" in web_data:
            for f in web_data["findings"]:
                if "location" in f: endpoints.append(f["location"])
        
        agent = GameExploitationAgent(state["target"], endpoints)
        result = await agent.execute()
        
        new_findings = []
        for f in result.get("findings", []):
            finding = {
                "title": f.get("title"),
                "severity": f.get("severity"),
                "description": f.get("description"),
                "location": f.get("location"),
                "tool": "game_exploit"
            }
            new_findings.append(finding)
            self.correlator.add_finding("game_exploitation", finding)

        return {
            "game_data": result,
            "findings": new_findings,
            "logs": [log_msg],
            "current_phase": "game_exploitation",
            "progress": 65
        }

    async def network_step(self, state: ScanState) -> Dict:
        """Phase 4: Deep Network Scan with AI banner analysis"""
        from apex_sentinel.api.server import ai_service
        import json
        import re
        log_msg = {"type": "log", "level": "INFO", "message": "[4/6] Starting Deep Network Scan..."}
        
        agent = NetworkScanAgent(state["target"], self.executor)
        result = await agent.execute()
        
        # Analyze findings with AI to identify obscure vulnerabilities
        raw_services = json.dumps(result.get('raw_data', {}).get('services', []), indent=2)
        prompt = (
            f"Review these service versions for {state['target']}:\n{raw_services}\n"
            "Identify known exploitable versions (e.g., old OpenSSH, vulnerable SMB). "
            "Return a JSON list of findings: [{'title', 'severity', 'description', 'location'}]."
        )
        
        new_findings = []
        try:
            ai_resp = await ai_service.get_response(prompt)
            clean_resp = re.sub(r'```json|```', '', ai_resp).strip()
            ai_findings = json.loads(clean_resp)
            for f in ai_findings:
                f["tool"] = "ai_network_analysis"
                new_findings.append(f)
                self.correlator.add_finding("network_scan", f)
        except:
            # Fallback to the agent's basic findings
            if "findings" in result:
                for f in result["findings"]:
                    finding = {
                        "title": f.get("title"),
                        "severity": f.get("severity"),
                        "description": f.get("description"),
                        "location": f.get("location"),
                        "tool": "network_agent"
                    }
                    new_findings.append(finding)
                    self.correlator.add_finding("network_scan", finding)

        return {
            "network_data": result,
            "findings": new_findings,
            "logs": [log_msg],
            "current_phase": "network_scan",
            "progress": 75
        }

    async def research_step(self, state: ScanState) -> Dict:
        """Phase 4.5: AI Research & Exploit Analysis"""
        from apex_sentinel.ai.llm_client import llm_client
        
        log_msg = {"type": "log", "level": "INFO", "message": "[Research] Analyzing service versions for exploits..."}
        logs = [log_msg]
        new_findings = []
        
        # 1. Identify interesting services from Network Data
        targets_to_research = []
        net_data = state.get("network_data", {})
        
        # Extract services with versions
        if 'raw_data' in net_data and 'services' in net_data['raw_data']:
            for svc in net_data['raw_data']['services']:
                name = svc.get('name', '')
                version = svc.get('version', '')
                if version and name and name != "unknown":
                    targets_to_research.append(f"{name} {version}")

        # 2. Perform Research
        research_results = {}
        for target_svc in targets_to_research[:3]: # Limit to top 3 to save time/rate limits
            logs.append({"type": "log", "level": "INFO", "message": f"Searching exploits for: {target_svc}"})
            
            # Search
            search_hits = await self.executor.perform_research(f"{target_svc} exploit vulnerability github")
            
            if search_hits:
                # Analyze
                analysis = await llm_client.analyze_research_results(target_svc, search_hits)
                
                if analysis.get("vulnerable"):
                    logs.append({"type": "log", "level": "CRITICAL", "message": f"Potential Exploit found for {target_svc}!"})
                    
                    f = {
                        "title": f"Vulnerable Service: {target_svc}",
                        "severity": "HIGH",
                        "description": analysis.get("description"),
                        "location": state["target"],
                        "tool": "ai_research",
                        "remediation": f"Try: {analysis.get('suggested_command')}"
                    }
                    new_findings.append(f)
                    self.correlator.add_finding("research", f)
                    
                    # If command suggested, maybe try it? (Optional, risky)
            
            research_results[target_svc] = search_hits

        return {
            "research_data": research_results,
            "findings": new_findings,
            "logs": logs,
            "current_phase": "research",
            "progress": 80
        }

    def check_access_condition(self, state: ScanState) -> str:
        """Conditional Edge: Check if we have credentials or shell access"""
        if state.get("creds") or state.get("shell_access"):
            return "access_gained"
        return "no_access"

    async def exfil_step(self, state: ScanState) -> Dict:
        """Phase 5: Data Exfiltration (Simulated)"""
        log_msg = {"type": "log", "level": "WARNING", "message": "[5/6] Access Confirmed. Starting Data Exfiltration..."}
        
        agent = DataExfiltrationAgent(state.get("creds", {}))
        result = await agent.execute()
        
        new_findings = []
        for f in result.get("findings", []):
            finding = {
                "title": f.get("title"),
                "severity": f.get("severity"),
                "description": f.get("description"),
                "location": f.get("location"),
                "tool": "exfil_agent"
            }
            new_findings.append(finding)
            self.correlator.add_finding("exfiltration", finding)

        return {
            "exfil_data": result,
            "findings": new_findings,
            "logs": [log_msg],
            "current_phase": "exfiltration",
            "progress": 85
        }

    async def privesc_step(self, state: ScanState) -> Dict:
        """Phase 6: Privilege Escalation"""
        log_msg = {"type": "log", "level": "WARNING", "message": "[6/6] Attempting Privilege Escalation..."}
        
        agent = PrivilegeEscalationAgent(state.get("shell_access", False))
        result = await agent.execute()
        
        new_findings = []
        for f in result.get("findings", []):
            finding = {
                "title": f.get("title"),
                "severity": f.get("severity"),
                "description": f.get("description"),
                "location": f.get("location"),
                "tool": "privesc_agent"
            }
            new_findings.append(finding)
            self.correlator.add_finding("privilege_escalation", finding)

        return {
            "privesc_data": result,
            "findings": new_findings,
            "logs": [log_msg],
            "current_phase": "privilege_escalation",
            "progress": 95
        }

    async def report_step(self, state: ScanState) -> Dict:
        """Final Phase: Reporting & Correlation Analysis"""
        
        # Perform final correlation analysis
        risk_analysis = self.correlator.calculate_real_risk()
        
        # Log chains if found
        logs = [{"type": "log", "level": "SUCCESS", "message": "Mission Complete. Generating Report..."}]
        if risk_analysis['chains']:
            logs.append({"type": "log", "level": "CRITICAL", "message": f"Identified {len(risk_analysis['chains'])} exploitation chains!"})
            for chain in risk_analysis['chains']:
                logs.append({"type": "log", "level": "CRITICAL", "message": f"Chain: {chain['type']}"})

        return {
            "risk_analysis": risk_analysis,
            "logs": logs,
            "current_phase": "reporting",
            "progress": 100
        }

    # --- Execution Wrapper ---

    async def execute_full_pentest(self) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Runs the LangGraph workflow and yields events for the API server.
        Adapts LangGraph state updates to the event stream format expected by the frontend.
        """
        
        # Initial State
        initial_state: ScanState = {
            "target": self.target,
            "mission_id": "init",
            "recon_data": {},
            "auth_data": {},
            "web_data": {},
            "network_data": {},
            "research_data": {},
            "exfil_data": {},
            "privesc_data": {},
            "game_data": {},
            "creds": {},
            "shell_access": False,
            "findings": [],
            "logs": [],
            "current_phase": "init",
            "progress": 0,
            "risk_analysis": {}
        }

        # Stream updates from the graph
        async for output in self.graph.astream(initial_state):
            # output is a dict where key is node name, value is the state update from that node
            for node_name, state_update in output.items():
                
                # 1. Yield Progress
                if "progress" in state_update:
                    yield {
                        "type": "progress",
                        "phase": state_update.get("current_phase", node_name),
                        "percent": state_update["progress"]
                    }

                # 2. Yield Logs
                if "logs" in state_update:
                    for log in state_update["logs"]:
                        yield log

                # 3. Yield Findings
                if "findings" in state_update:
                    for finding in state_update["findings"]:
                        yield {
                            "type": "finding",
                            "data": finding
                        }

                # Yield Risk Analysis if available (at end)
                if "risk_analysis" in state_update:
                    yield {
                        "type": "risk_analysis",
                        "data": state_update["risk_analysis"]
                    }

                # 4. Yield Phase Data (for report generation)
                # Map node names to data keys
                data_map = {
                    "reconnaissance": "recon_data",
                    "authentication": "auth_data",
                    "web_scanning": "web_data",
                    "game_exploitation": "game_data",
                    "network_scan": "network_data",
                    "research": "research_data",
                    "exfiltration": "exfil_data",
                    "privilege_escalation": "privesc_data"
                }
                
                if node_name in data_map:
                    data_key = data_map[node_name]
                    if data_key in state_update:
                        yield {
                            "type": "phase_data",
                            "phase": node_name,
                            "data": state_update[data_key]
                        }
                
                # 5. Special Stat Updates (e.g. Port Counts)
                if node_name == "reconnaissance" and "recon_data" in state_update:
                    recon_res = state_update["recon_data"]
                    if 'results' in recon_res:
                        nmap_res = next((r for r in recon_res['results'] if r.get('type') == 'nmap'), None)
                        if nmap_res and 'ports' in nmap_res:
                            yield {"type": "stat", "key": "ports", "value": len(nmap_res['ports'])}
                
                # Update port counts again after deep network scan
                if node_name == "network_scan" and "network_data" in state_update:
                    net_res = state_update["network_data"]
                    if 'raw_data' in net_res and 'open_ports' in net_res['raw_data']:
                        yield {"type": "stat", "key": "ports", "value": len(net_res['raw_data']['open_ports'])}
