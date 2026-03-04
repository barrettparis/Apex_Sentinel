import asyncio
import json
import logging
import uuid
import threading
from datetime import datetime
from typing import Dict, Any, List, Optional

from flask import Flask, jsonify, request, render_template, redirect
from flask_cors import CORS
from pathlib import Path
import os
import subprocess
import multiprocessing
import requests
import time

from apex_sentinel.tools.shell import ShellTool
from apex_sentinel.ai.llm_client import llm_client # Import the new global LLM client
from apex_sentinel.core.config import settings # Import settings here for direct use
from apex_sentinel.agents.attacker import attacker_agent

logger = logging.getLogger(__name__)

# In-memory storage for the session
SCAN_HISTORY = []
VULNERABILITIES = []
REPORTS = []

# ====================================================================
# PERSISTENCE LAYER
# ====================================================================

DATA_DIR = Path(__file__).resolve().parent.parent / 'data'

def ensure_data_dir():
    if not DATA_DIR.exists():
        DATA_DIR.mkdir(parents=True, exist_ok=True)

def save_data():
    """Save in-memory lists to JSON files."""
    ensure_data_dir()
    try:
        (DATA_DIR / 'scans.json').write_text(json.dumps(SCAN_HISTORY, indent=2))
        (DATA_DIR / 'vulns.json').write_text(json.dumps(VULNERABILITIES, indent=2))
        (DATA_DIR / 'reports.json').write_text(json.dumps(REPORTS, indent=2))
    except Exception as e:
        print(f"Error saving data: {e}")

def load_data():
    """Load data from JSON files into memory."""
    global SCAN_HISTORY, VULNERABILITIES, REPORTS
    ensure_data_dir()
    try:
        if (DATA_DIR / 'scans.json').exists():
            content = (DATA_DIR / 'scans.json').read_text()
            if content.strip(): SCAN_HISTORY[:] = json.loads(content)
            
        if (DATA_DIR / 'vulns.json').exists():
            content = (DATA_DIR / 'vulns.json').read_text()
            if content.strip(): VULNERABILITIES[:] = json.loads(content)
            
        if (DATA_DIR / 'reports.json').exists():
            content = (DATA_DIR / 'reports.json').read_text()
            if content.strip(): REPORTS[:] = json.loads(content)
    except Exception as e:
        print(f"Error loading data: {e}")

# ====================================================================
# AI ORCHESTRATION LOGIC
# ====================================================================

class AutonomousMission:
    """
    The AI 'Brain' that orchestrates the attack flow.
    Delegates tasks between Recon, Analysis, Execution, and Exploitation phases.
    """
    def __init__(self, target, shell_tool, selected_tools=None, instruction=None):
        self.target = target
        self.shell_tool = shell_tool
        self.selected_tools = selected_tools or []
        self.instruction = instruction
        self.mission_id = str(uuid.uuid4())[:8]
        
    async def run(self):
        """Execute the full mission lifecycle."""
        print(f"[*] Starting Mission {self.mission_id} against {self.target}")
        
        # PHASE 1: RECONNAISSANCE (Delegated to Nmap)
        if not self.selected_tools or 'nmap' in self.selected_tools:
            scan_output = await self._phase_recon()
        else:
            scan_output = "Skipped default Nmap recon based on tool selection."
        
        # PHASE 2: STRATEGIC ANALYSIS (Delegated to AI)
        attack_plan = await self._phase_analyze(scan_output)
        
        # PHASE 3: EXECUTION (Delegated to Shell/Tools)
        if attack_plan:
            await self._phase_execute(attack_plan)
            
        # PHASE 4: EXPLOITATION (Custom Attack Generation)
        if VULNERABILITIES:
            await self._phase_exploit()
        
        # PHASE 5: REPORTING
        self._phase_report()
        
        save_data() # Persist all changes
        print(f"[*] Mission {self.mission_id} Completed")

    async def _phase_recon(self):
        """Run Nmap and record results."""
        # Use nmap path from settings or default to nmap
        nmap_cmd = settings.nmap_path if settings.nmap_path else 'nmap'
        
        if settings.tor_enabled:
            # Use Connect Scan (-sT) and No Ping (-Pn) for Tor compatibility
            cmd = f"{nmap_cmd} -sT -Pn -sV -T4 --open --proxies {settings.tor_socks_proxy} {self.target}"
        else:
            cmd = f"{nmap_cmd} -sV -T4 --open {self.target}"
        
        # Execute via shell tool
        result = await self.shell_tool.execute(cmd)
        output = result.get('stdout', '') + result.get('stderr', '')
        
        # Record Scan
        scan_entry = {
            'id': str(uuid.uuid4())[:8],
            'tool': 'nmap (auto)',
            'target': self.target,
            'status': 'Completed' if not result.get('error') else 'Failed',
            'output': output,
            'timestamp': datetime.now().isoformat()
        }
        SCAN_HISTORY.append(scan_entry)
        
        # Parse vulns immediately
        from apex_sentinel.tools.network.nmap import NmapTool
        vulns = NmapTool.parse_output(self.target, output, scan_entry['timestamp'])
        VULNERABILITIES.extend(vulns)
        
        save_data() # Persist immediately
        return output

    async def _phase_analyze(self, scan_output) -> List[str]:
        """Ask AI to analyze open ports and suggest next steps."""
        
        tools_context = f"Authorized Tools: {', '.join(self.selected_tools)}" if self.selected_tools else "Authorized Tools: All available system tools"
        user_instruction = f"User Instruction: {self.instruction}\n" if self.instruction else ""

        prompt = (
            f"Target: {self.target}\n"
            f"{user_instruction}"
            f"{tools_context}\n"
            f"Scan Results:\n{scan_output}\n\n"
            "Analyze the results and the user instruction.\n"
            "Then, generate a JSON list of up to 3 specific shell commands to execute the next phase.\n"
            "IMPORTANT: You must prioritize using the Authorized Tools listed above if applicable to the instruction.\n"
            "Format: JSON ONLY. List of strings. Example: [\"curl -I http://target\", \"nuclei -u target\"]\n"
            "Do not include explanations. Do not include markdown formatting."
        )

        # Ensure LLM client is initialized
        llm_client.initialize_llm()

        # Check for provider and configuration
        if not (settings.ai_provider or settings.custom_api_url):
            print("No AI provider configured. Skipping analysis.")
            return []

        # Route to appropriate provider using the centralized LLM client's chat method
        try:
            # We'll use a chat invocation here, with a system prompt to enforce JSON output
            system_prompt_json_output = "You are a security automation engine. Output valid JSON list of strings only. Do not include markdown."
            messages = [HumanMessage(content=system_prompt_json_output), HumanMessage(content=prompt)]
            
            response_content = await llm_client.ainvoke_chat(messages, temperature=0.0)
            if isinstance(response_content, str) and response_content.startswith("Error:"):
                print(f"AI Analysis failed: {response_content}")
                return []
            
            content_to_parse = response_content.content if hasattr(response_content, 'content') else response_content
            return self._extract_json_list(content_to_parse)
        except Exception as e:
            print(f"AI Analysis failed: {e}")
            return []

    def _extract_json_list(self, content: str) -> List[str]:
        """Extract JSON list from AI response."""
        start = content.find('[')
        end = content.rfind(']') + 1
        if start != -1 and end != -1:
            try:
                return json.loads(content[start:end])
            except:
                pass
        return []

    async def _phase_execute(self, commands):
        """Execute the AI-suggested commands."""
        for cmd in commands:
            # Safety check
            if "rm " in cmd or "mkfs" in cmd or "dd " in cmd: continue
            
            # Replace placeholders if AI left them (basic check)
            cmd = cmd.replace("target", self.target)
            
            # Route through Tor if enabled
            if settings.tor_enabled and not cmd.strip().startswith('proxychains'):
                cmd = f"proxychains {cmd}"
            
            result = await self.shell_tool.execute(cmd)
            output = result.get('stdout', '')
            
            # Log as a 'Probe' scan
            SCAN_HISTORY.append({
                'id': str(uuid.uuid4())[:8],
                'tool': 'ai_probe',
                'target': self.target,
                'status': 'Completed',
                'output': f"CMD: {cmd}\n\n{output}\n\nSTDERR: {result.get('stderr', '')}",
                'timestamp': datetime.now().isoformat()
            })
            
            # Simple heuristic: If output contains specific keywords, flag vuln
            lower_out = output.lower()
            if '200 ok' in lower_out or 'vulnerable' in lower_out or 'root:' in lower_out or 'admin' in lower_out:
                VULNERABILITIES.append({
                    'id': str(uuid.uuid4())[:8],
                    'title': f"AI Detected Anomaly via {cmd.split()[0]}",
                    'severity': 'HIGH',
                    'target': self.target,
                    'description': f"Command '{cmd}' returned suspicious output indicating potential vulnerability.",
                    'timestamp': datetime.now().isoformat()
                })
            
            save_data() # Persist after every command

    async def _phase_exploit(self):
        """Attempt to exploit discovered vulnerabilities using Attacker Agent."""
        print(f"[*] Starting Exploitation Phase for {self.target}")
        
        # Filter vulns for this target
        target_vulns = [v for v in VULNERABILITIES if v.get('target') == self.target]
        
        if not target_vulns:
            return

        try:
            # Run the attacker agent to generate and execute custom exploit script
            result = await attacker_agent(self.target, target_vulns)
            
            if result.get("success"):
                exploit_data = result.get("exploit_result", {})
                SCAN_HISTORY.append({
                    'id': str(uuid.uuid4())[:8],
                    'tool': 'attacker_agent',
                    'target': self.target,
                    'status': 'Exploited',
                    'output': f"Exploit Successful!\nResult: {json.dumps(exploit_data, indent=2)}",
                    'timestamp': datetime.now().isoformat()
                })
                
                # Log a critical finding
                VULNERABILITIES.append({
                    'id': str(uuid.uuid4())[:8],
                    'title': "Successful Exploitation",
                    'severity': "CRITICAL",
                    'target': self.target,
                    'description': f"System was compromised via automated exploit.\nDetails: {json.dumps(exploit_data)}",
                    'timestamp': datetime.now().isoformat()
                })
                save_data()
            else:
                print(f"[-] Exploitation attempt finished without session.")
                
        except Exception as e:
            print(f"[-] Exploitation phase failed: {e}")

    def _phase_report(self):
        """Generate a mission summary."""
        REPORTS.append({
            'id': self.mission_id,
            'title': f'Autonomous Mission Report - {self.target}',
            'timestamp': datetime.now().isoformat(),
            'content': f"Mission {self.mission_id} completed. Analyzed {self.target}. See Vulnerabilities tab for details.",
            'type': 'Mission'
        })

# ... (rest of the file remains unchanged)
