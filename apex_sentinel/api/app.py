"""
Apex Sentinel Web API - Real Implementation
"""

from flask import Flask, jsonify, request, render_template, redirect
from flask_cors import CORS
from pathlib import Path
import json
from datetime import datetime
import logging
from typing import Dict, Any, List
import asyncio
import subprocess
import multiprocessing
import requests
import uuid
import threading
import os
from langchain_core.messages import HumanMessage, SystemMessage # Import BaseMessage types
from apex_sentinel.tools.shell import ShellTool
from apex_sentinel.ai.llm_client import llm_client # Import the new global LLM client
from apex_sentinel.core.config import settings # Import settings here for direct use

logger = logging.getLogger(__name__)


def update_env(key: str, value: Any):
    """Helper to persist settings to .env file in project root"""
    try:
        # Resolve path relative to this file: api/app.py -> api -> apex_sentinel -> ROOT
        root_dir = Path(__file__).resolve().parent.parent.parent
        env_path = root_dir / '.env'
        
        if not env_path.exists():
            env_path.touch()
            
        lines = env_path.read_text().splitlines()
        new_lines = []
        key_found = False
        
        # Convert value to string
        if isinstance(value, bool):
            str_val = str(value).lower()
        else:
            str_val = str(value)
        
        for line in lines:
            if line.strip().startswith(f"{key}="):
                new_lines.append(f"{key}={str_val}")
                key_found = True
            else:
                new_lines.append(line)
        
        if not key_found:
            new_lines.append(f"{key}={str_val}")
            
        env_path.write_text('\n'.join(new_lines) + '\n')
        print(f"Saved {key} to {env_path}") # Debug log
    except Exception as e:
        print(f"Failed to save to .env: {e}")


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


async def generate_ai_command(prompt: str) -> str: # Removed api_key parameter
    """Convert natural language to shell command using configured AI provider."""
    
    system_prompt = (
        "You are an expert Linux security engineer. "
        "Convert the user's natural language request into a single, executable bash command. "
        "Output ONLY the raw command string. Do not use markdown, backticks, or explanations. "
        "Ensure the command is syntactically correct and safe to run in a pentesting environment. "
        "If the request is malicious to the host system itself (like rm -rf /), return 'echo \"Error: Unsafe command blocked\"'."
    )
    
    # Auto-detection for Ollama and updating env is now part of LLMClient's responsibility
    # or should be handled at a higher level during settings initialization.
    # For now, ensure llm_client is initialized or re-initialized if settings change
    llm_client.initialize_llm() # Ensure LLM client is up-to-date with current settings

    if not (settings.ai_provider or settings.custom_api_url):
        return "echo 'Error: No AI provider configured. Please set up an API key or enable Ollama.'"
    
    # Use the centralized LLM client for command generation
    return await llm_client.ainvoke_command_generation(prompt, system_prompt)


# ====================================================================
# AI ORCHESTRATION LOGIC
# ====================================================================

class AutonomousMission:
    """
    The AI 'Brain' that orchestrates the attack flow.
    Delegates tasks between Recon, Analysis, and Execution phases.
    """
    def __init__(self, target, shell_tool, selected_tools=None, instruction=None): # Removed settings parameter as it's global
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
        attack_plan = await self._phase_analyze(scan_output) # Made async
        
        # PHASE 3: EXECUTION (Delegated to Shell/Tools)
        if attack_plan:
            await self._phase_execute(attack_plan)
        
        # PHASE 4: REPORTING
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
        
        # Parse vulns immediately - WILL BE UPDATED IN NEXT STEP TO USE NMAPTOOL
        from apex_sentinel.tools.network.nmap import NmapTool # Import NmapTool here for parsing
        vulns = NmapTool.parse_output(self.target, output, scan_entry['timestamp']) # Use NmapTool's static method
        VULNERABILITIES.extend(vulns)
        
        save_data() # Persist immediately
        return output

    async def _phase_analyze(self, scan_output) -> List[str]: # Made async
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
            messages = [SystemMessage(content=system_prompt_json_output), HumanMessage(content=prompt)]
            
            response_content = await llm_client.ainvoke_chat(messages, temperature=0.0) # Lower temp for deterministic JSON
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

    def _phase_report(self):
        """Generate a mission summary."""
        REPORTS.append({
            'id': self.mission_id,
            'title': f'Autonomous Mission Report - {self.target}',
            'timestamp': datetime.now().isoformat(),
            'content': f"Mission {self.mission_id} completed. Analyzed {self.target}. See Vulnerabilities tab for details.",
            'type': 'Mission'
        })


def create_app(current_settings): # Renamed settings to current_settings to avoid conflict with global settings
    """Create Flask app with real endpoints."""
    
    app = Flask(__name__)
    CORS(app)
    app.config['JSON_SORT_KEYS'] = False
    
    # Initialize Shell Tool globally for the app context
    shell_tool = ShellTool()
    
    # Load persisted data
    load_data()

    # Re-initialize the global LLM client to ensure it picks up current settings
    llm_client.initialize_llm()

    # ====================================================================
    # SETTINGS ENDPOINTS
    # ====================================================================
    
    @app.route('/api/settings', methods=['GET'])
    def get_settings():
        """Get all current settings (excluding sensitive data)."""
        # Use global settings
        return jsonify({
            'ai': {
                'provider': settings.ai_provider,
                'claude_configured': bool(settings.claude_api_key),
                'claude_model': settings.claude_model,
                'openrouter_configured': bool(settings.openrouter_api_key),
                'openrouter_model': settings.openrouter_model,
                'custom_configured': bool(settings.custom_api_url and settings.custom_api_key),
                'custom_api_url': settings.custom_api_url,
                'custom_api_model': settings.custom_api_model,
                'ollama_configured': settings.ollama_enabled,
                'ollama_model': settings.ollama_model,
                'ollama_base_url': settings.ollama_base_url,
            },
            'network': {
                'tor_enabled': settings.tor_enabled,
                'tor_proxy': settings.tor_socks_proxy,
            },
            'tools': {
                'nmap_enabled': settings.nmap_enabled,
                'nmap_available': settings.has_nmap,
            },
            'scanning': {
                'scan_timeout': settings.scan_timeout,
            }
        })
    
    @app.route('/api/settings/ai', methods=['POST'])
    def update_ai_settings():
        """Update AI API configuration."""
        data = request.get_json()
        
        # Update global settings object
        if 'provider' in data:
            settings.ai_provider = data['provider']
            update_env('AI_PROVIDER', data['provider'])
        
        if 'claude_api_key' in data:
            settings.claude_api_key = data['claude_api_key']
            update_env('CLAUDE_API_KEY', data['claude_api_key'])
            print(f"Claude API key set (length: {len(data['claude_api_key'])})")
        
        if 'openrouter_api_key' in data:
            settings.openrouter_api_key = data['openrouter_api_key']
            update_env('OPENROUTER_API_KEY', data['openrouter_api_key'])

        if 'custom_api_url' in data:
            settings.custom_api_url = data['custom_api_url']
            update_env('CUSTOM_API_URL', data['custom_api_url'])

        if 'custom_api_key' in data:
            settings.custom_api_key = data['custom_api_key']
            update_env('CUSTOM_API_KEY', data['custom_api_key'])

        if 'custom_api_model' in data:
            settings.custom_api_model = data['custom_api_model']
            update_env('CUSTOM_API_MODEL', data['custom_api_model'])
        
        if 'ollama_model' in data:
            settings.ollama_model = data['ollama_model']
            update_env('OLLAMA_MODEL', data['ollama_model'])
        
        if 'openrouter_model' in data:
            settings.openrouter_model = data['openrouter_model']
            update_env('OPENROUTER_MODEL', data['openrouter_model'])

        # Re-initialize LLM client after settings update
        llm_client.initialize_llm()
        
        return jsonify({
            'success': True,
            'message': 'AI settings updated',
            'configured': settings.has_ai_configured or bool(settings.custom_api_url),
            'provider': settings.ai_provider
        })
    
    @app.route('/api/settings/network', methods=['POST'])
    def update_network_settings():
        """Update Network/Tor configuration."""
        data = request.get_json()
        
        if 'tor_enabled' in data:
            settings.tor_enabled = data['tor_enabled']
            update_env('TOR_ENABLED', data['tor_enabled'])
            
        if 'tor_socks_proxy' in data:
            settings.tor_socks_proxy = data['tor_socks_proxy']
            update_env('TOR_SOCKS_PROXY', data['tor_socks_proxy'])
            
        return jsonify({
            'success': True,
            'message': 'Network settings updated',
            'tor_enabled': settings.tor_enabled
        })

    @app.route('/api/settings/tools', methods=['POST'])
    def update_tool_settings():
        """Update tool configuration."""
        data = request.get_json()
        
        if 'nmap_enabled' in data:
            settings.nmap_enabled = data['nmap_enabled']
            update_env('NMAP_ENABLED', data['nmap_enabled'])
        
        return jsonify({
            'success': True,
            'message': 'Tool settings updated',
            'tools_available': settings.get_configured_tools()
        })

    @app.route('/api/settings/ai/test', methods=['POST'])
    async def test_ai_connection():
        """Test connection to AI provider."""
        data = request.get_json()
        provider = data.get('provider')
        api_key = data.get('api_key')
        base_url = data.get('base_url')
        
        result = await llm_client.test_connection(provider, api_key=api_key, base_url=base_url)
        return jsonify(result)

    # ====================================================================
    # DASHBOARD ENDPOINTS (NEW)
    # ====================================================================

    @app.route('/api/dashboard/summary', methods=['GET'])
    def get_dashboard_summary():
        """Get aggregated summary stats for dashboard."""
        
        # Count vulnerabilities by severity
        severity_counts = {'HIGH': 0, 'MEDIUM': 0, 'LOW': 0, 'INFO': 0}
        for v in VULNERABILITIES:
            sev = v.get('severity', 'INFO')
            if sev in severity_counts:
                severity_counts[sev] += 1
        
        # Get recent activity (combine scans and reports)
        activity = []
        for s in SCAN_HISTORY:
            activity.append({
                'type': 'scan',
                'title': f"Scan: {s['target']}",
                'status': s['status'],
                'timestamp': s['timestamp']
            })
        for r in REPORTS:
            activity.append({
                'type': 'report',
                'title': r['title'],
                'status': 'Generated',
                'timestamp': r['timestamp']
            })
            
        # Sort by timestamp desc and take top 5
        recent_activity = sorted(activity, key=lambda x: x['timestamp'], reverse=True)[:5]

        # Determine AI provider status - rely on global settings and llm_client
        ai_provider = settings.ai_provider
        ai_configured = bool(llm_client._llm_chat_instance or llm_client._chat_model_name)
        
        # Check if Ollama is reachable if that's the selected provider
        ollama_reachable = None
        if ai_provider == "ollama":
            # This check can remain here as it's a specific network check
            try:
                resp = requests.get(settings.ollama_base_url + "/api/tags", timeout=1)
                ollama_reachable = resp.status_code == 200
            except:
                ollama_reachable = False

        return jsonify({
            'stats': {
                'total_scans': len(SCAN_HISTORY),
                'total_vulns': len(VULNERABILITIES),
                'high_severity': severity_counts['HIGH'],
                'reports_generated': len(REPORTS)
            },
            'recent_activity': recent_activity,
            'ai': {
                'provider': ai_provider,
                'configured': ai_configured,
                'ollama_reachable': ollama_reachable,
                'ollama_base_url': settings.ollama_base_url if ai_provider == "ollama" else None
            }
        })

    # ====================================================================
    # DATA RETRIEVAL ENDPOINTS (NEW)
    # ====================================================================

    @app.route('/api/scans', methods=['GET'])
    def get_scans():
        """Get scan history."""
        return jsonify(sorted(SCAN_HISTORY, key=lambda x: x['timestamp'], reverse=True))

    @app.route('/api/vulnerabilities', methods=['GET'])
    def get_vulnerabilities():
        """Get detected vulnerabilities."""
        return jsonify(VULNERABILITIES)

    @app.route('/api/reports', methods=['GET'])
    def get_reports():
        """Get generated reports."""
        return jsonify(sorted(REPORTS, key=lambda x: x['timestamp'], reverse=True))

    @app.route('/api/reports/generate', methods=['POST'])
    def generate_report():
        """Generate a new executive report based on current data."""
        report_id = str(uuid.uuid4())[:8]
        timestamp = datetime.now().isoformat()
        
        # Calculate stats
        total_scans = len(SCAN_HISTORY)
        high_severity = len([v for v in VULNERABILITIES if v['severity'] == 'HIGH'])
        
        # Simple HTML Report Generation
        content = f"""
        <h1>Security Assessment Report #{report_id}</h1>
        <p><strong>Date:</strong> {timestamp}</p>
        <p><strong>Scans Performed:</strong> {total_scans}</p>
        <p><strong>Critical Issues:</strong> {high_severity}</p>
        <hr>
        <h3>Vulnerability Summary</h3>
        <ul>
        """
        
        for vuln in VULNERABILITIES:
            content += f"<li>[{vuln['severity']}] {vuln['title']} ({vuln['target']})</li>"
        
        content += "</ul>"
        
        report = {
            'id': report_id,
            'title': f'Executive Summary - {datetime.now().strftime("%Y-%m-%d %H:%M")}',
            'timestamp': timestamp,
            'content': content,
            'type': 'Executive'
        }
        
        REPORTS.append(report)
        save_data()
        return jsonify(report)

    # ====================================================================
    # TOOL MANAGEMENT ENDPOINTS (NEW)
    # ====================================================================

    @app.route('/api/tools', methods=['GET'])
    def get_tools():
        """Get list of available tools."""
        from apex_sentinel.tools.registry import registry
        return jsonify({
            'tools': registry.list_tools(), # Use the new list_tools method
            'details': {
                'shell': {
                    'available': True,
                    'description': 'Execute shell commands'
                },
                'nmap': {
                    'available': True, # NmapTool is a built-in tool now
                    'description': 'Network mapper - scan open ports and services'
                },
                'metasploit': {
                    'available': bool(registry.get("metasploit")), # Check registry for actual availability
                    'description': 'Exploitation framework'
                },
                'nuclei': {
                    'available': True, # NucleiTool is a built-in tool now
                    'description': 'Vulnerability scanner'
                },
                'subfinder': {
                    'available': True, # SubfinderTool is a built-in tool now
                    'description': 'Subdomain enumeration'
                },
                'httpx': {
                    'available': True, # HttpxTool is a built-in tool now
                    'description': 'HTTP toolkit'
                },
                'skipfish': {
                    'available': bool(registry.get("skipfish")), # Check registry for actual availability
                    'description': 'Web application scanner'
                }
            }
        })

    @app.route('/api/tools/execute', methods=['POST'])
    async def execute_tool(): # Made async
        """Execute a registered tool."""
        from apex_sentinel.tools.registry import registry
        data = request.get_json()
        tool_name = data.get('tool')
        
        # Pass kwargs to tool.execute
        # Explicitly extract 'target' and 'options' as these are common arguments for our tools
        target = data.get('target')
        options = data.get('options')
        domain = data.get('domain')
        command = data.get('command') # For shell and generic tools
        # All other kwargs will be passed through
        kwargs = {k: v for k, v in data.items() if k not in ['tool', 'target', 'options', 'domain', 'command']}


        tool = registry.get(tool_name)
        if not tool:
            return jsonify({'error': 'Tool not found'}), 404
        
        # Execute the tool with provided arguments
        try:
            # Dynamically pass arguments based on what the tool expects
            # This is a simplified approach, a more robust solution would inspect tool signature
            if tool_name == "nmap":
                result = await tool.execute(target=target, options=options)
            elif tool_name == "subfinder":
                result = await tool.execute(domain=domain)
            elif tool_name == "httpx":
                # httpx expects a list of targets
                result = await tool.execute(targets=[target])
            elif tool_name == "nuclei":
                result = await tool.execute(target=target, options=options)
            elif tool_name == "shell": # Direct shell execution
                if not command:
                    return jsonify({'error': 'Command required for shell tool'}), 400
                result = await tool.execute(command=command, **kwargs) # Pass remaining kwargs too
            else: # For generic discovered tools, pass all relevant kwargs
                tool_kwargs = {}
                if target: tool_kwargs['target'] = target
                if options: tool_kwargs['options'] = options
                if domain: tool_kwargs['domain'] = domain
                if command: tool_kwargs['command'] = command # Allow direct command for generic tools if applicable
                tool_kwargs.update(kwargs) # Add any remaining kwargs
                result = await tool.execute(**tool_kwargs)
            
            return jsonify(result)
        except TypeError as te:
            # Log the full traceback for TypeError during tool execution
            logger.exception(f"Error executing tool {tool_name}: Invalid arguments. {te}")
            return jsonify({'error': f"Error executing tool {tool_name}: Invalid arguments. {te}. Check tool definition."}), 400
        except Exception as e:
            logger.exception(f"Error executing tool {tool_name}: {e}") # Log exception details
            return jsonify({'error': str(e)}), 500

    # ====================================================================
    # TERMINAL ENDPOINTS
    # ====================================================================

    @app.route('/api/terminal', methods=['POST'])
    async def terminal_execute():
        """Execute shell command with AI support."""
        data = request.get_json()
        command = data.get('command')
        
        if not command:
            return jsonify({'error': 'Command required'}), 400
            
        ai_generated = None
        
        # Intercept AI commands
        if command.strip().startswith('ai '):
            # No longer need settings.has_ai_configured or settings.custom_api_url check here
            # llm_client.initialize_llm() covers it.
            if not (settings.ai_provider or settings.custom_api_url):
                return jsonify({
                    'error': 'AI API Key or Custom URL not configured. Go to Settings.'
                })
            
            natural_query = command[3:].strip()
            # Generate the real command using the global async function
            real_command = await generate_ai_command(natural_query) # Await the async function
            ai_generated = real_command
            command = real_command # Swap for execution

        # Execute using the persistent shell tool
        result = await shell_tool.execute(command)
        
        # Intelligent Output Capture
        # If the command was a scan tool, save it to history automatically
        cmd_base = command.split()[0]
        if cmd_base in ['nmap', 'masscan', 'nikto']:
            timestamp = datetime.now().isoformat()
            # Naive target extraction (usually last arg)
            parts = command.split()
            target = parts[-1] if len(parts) > 1 else "unknown"

            # Save Scan
            SCAN_HISTORY.append({
                'id': str(uuid.uuid4())[:8],
                'tool': cmd_base,
                'target': target,
                'status': 'Completed' if not result.get('error') else 'Failed',
                'output': result.get('stdout', '') + result.get('stderr', ''),
                'timestamp': timestamp
            })
            
            # Parse Vulns (specifically for nmap) - WILL BE UPDATED IN NEXT STEP TO USE NMAPTOOL
            if cmd_base == 'nmap':
                from apex_sentinel.tools.network.nmap import NmapTool # Import NmapTool here for parsing
                vulns = NmapTool.parse_output(target, result.get('stdout', ''), timestamp)
                VULNERABILITIES.extend(vulns)
            
            save_data()
        
        # Attach the generated command to response if applicable
        if ai_generated:
            result['ai_command'] = ai_generated
            
        return jsonify(result)
    
    # ====================================================================
    # SCANNING ENDPOINTS
    # ====================================================================
    
    @app.route('/api/scan/nmap', methods=['POST'])
    async def nmap_scan(): # Made async
        """Run Nmap scan."""
        from apex_sentinel.tools.registry import registry # Import registry
        data = request.get_json()
        target = data.get('target')
        
        if not target:
            return jsonify({'error': 'Target required'}), 400
        
        # Use the NmapTool from the registry
        nmap_tool = registry.get("nmap")
        if not nmap_tool:
            return jsonify({
                'success': False,
                'error': 'Nmap tool not found or not available. Ensure it is installed and configured.',
                'tool': 'nmap',
                'target': target
            }), 404
        
        try:
            # Construct options dynamically
            nmap_options = "-sV -T4 --open"
            if settings.tor_enabled:
                nmap_options = f"-sT -Pn --proxies {settings.tor_socks_proxy} {nmap_options}"
            
            # Execute NmapTool through its execute method
            result = await nmap_tool.execute(target=target, options=nmap_options)
            
            success = not result.get('error')
            output = result.get('stdout', '') + result.get('stderr', '')
            timestamp = datetime.now().isoformat()

            # 1. Save to History
            scan_entry = {
                'id': str(uuid.uuid4())[:8],
                'tool': 'nmap',
                'target': target,
                'status': 'Completed' if success else 'Failed',
                'output': output,
                'timestamp': timestamp
            }
            SCAN_HISTORY.append(scan_entry)

            # 2. Parse for Vulnerabilities (Use NmapTool Helper)
            if success:
                # Assuming NmapTool will eventually have parse_output as a static method
                from apex_sentinel.tools.network.nmap import NmapTool # Import NmapTool here for parsing
                vulns = NmapTool.parse_output(target, output, timestamp)
                VULNERABILITIES.extend(vulns)
            
            save_data()
            return jsonify({
                'success': success,
                'tool': 'nmap',
                'target': target,
                'output': output,
                'timestamp': timestamp,
            })
        except Exception as e: # Catch any exceptions from tool.execute
            logger.error(f"Nmap scan failed: {e}")
            return jsonify({
                'success': False,
                'error': str(e),
                'tool': 'nmap',
                'target': target
            }), 500
    
    @app.route('/api/scan/ai', methods=['POST'])
    async def ai_scan():
        """Run AI-powered Autonomous Mission."""
        data = request.get_json()
        target = data.get('target')
        selected_tools = data.get('selected_tools', [])
        instruction = data.get('instruction', '')
        
        if not target:
            return jsonify({'error': 'Target required'}), 400
        
        # Check AI configuration via global settings
        if not (settings.ai_provider or settings.custom_api_url):
            return jsonify({
                'success': False,
                'error': 'AI API not configured. Set API keys or Custom URL in settings.',
                'tool': 'ai_scanner'
            })
        
        # Start Mission in Background Thread
        def run_async_mission():
            # Create new event loop for this thread
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            # Pass only necessary dependencies
            mission = AutonomousMission(target, shell_tool, selected_tools, instruction) # Removed settings here
            loop.run_until_complete(mission.run())
            loop.close()

        thread = threading.Thread(target=run_async_mission)
        thread.start()
        
        return jsonify({
            'success': True,
            'tool': 'ai_scanner',
            'target': target,
            'status': 'started',
            'message': 'Autonomous Mission Started. Check Dashboard for updates.',
            'timestamp': datetime.now().isoformat()
        })
    
    # ====================================================================
    # SYSTEM ENDPOINTS
    # ====================================================================
    
    @app.route('/health', methods=['GET'])
    def health():
        """Health check endpoint."""
        return jsonify({
            'status': 'healthy',
            'version': '1.0.0',
            'application': 'Apex Sentinel'
        })
    
    @app.route('/api/status', methods=['GET'])
    def api_status():
        """System status endpoint."""
        return jsonify({
            'application': 'Apex Sentinel',
            'version': '1.0.0',
            'ai_configured': bool(llm_client._llm_chat_instance or llm_client._chat_model_name),
            'tools_available': list(settings.get_configured_tools().keys()),
        })

    @app.route('/api/system/stats', methods=['GET'])
    def system_stats():
        """Get real system resource usage."""
        cpu_percent = 0
        mem_percent = 0
        
        try:
            # Calculate CPU Load (using loadavg as a proxy for container/linux envs)
            with open('/proc/loadavg', 'r') as f:
                load_1min = float(f.read().split()[0])
                cpu_count = multiprocessing.cpu_count()
                # Normalize load to percentage (capped at 100)
                cpu_percent = min(100.0, (load_1min / cpu_count) * 100)

            # Calculate Memory Usage
            with open('/proc/meminfo', 'r') as f:
                mem_info = {}
                for line in f:
                    parts = line.split()
                    if len(parts) >= 2:
                        mem_info[parts[0].rstrip(':')] = int(parts[1])
                
                if 'MemTotal' in mem_info and 'MemAvailable' in mem_info:
                    total = mem_info['MemTotal']
                    avail = mem_info['MemAvailable']
                    mem_percent = ((total - avail) / total) * 100
        except Exception:
            # Fail silently to 0 if not on Linux or permissions issue
            pass

        return jsonify({
            'cpu': round(cpu_percent, 1),
            'memory': round(mem_percent, 1)
        })
    
    @app.route('/login', methods=['GET', 'POST'])
    def login_redirect():
        """Redirect legacy login requests to dashboard."""
        return redirect('/')

    @app.route('/', methods=['GET'])
    def index():
        """Serve main dashboard."""
        return render_template('index.html')
    
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({'error': 'Endpoint not found'}), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        return jsonify({'error': 'Internal server error'}), 500
    
    return app


if __name__ == '__main__':
    # Initial load of settings from environment/dotenv
    from apex_sentinel.core.config import settings
    # The global llm_client will be initialized using these settings
    app = create_app(settings)
    app.run(debug=settings.flask_debug, host=settings.flask_host, port=settings.flask_port)
