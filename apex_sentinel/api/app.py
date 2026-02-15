"""
Apex Sentinel Web API - Real Implementation
"""

from flask import Flask, jsonify, request, render_template, redirect
from flask_cors import CORS
from pathlib import Path
import json
from datetime import datetime
from typing import Dict, Any, List
import asyncio
import subprocess
import multiprocessing
import requests
import uuid
import threading
import os
from apex_sentinel.tools.shell import ShellTool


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


def generate_with_ollama(prompt: str, system_prompt: str, settings, model: str) -> str:
    """Generate command using local Ollama."""
    try:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "stream": False
        }
        resp = requests.post(
            settings.ollama_base_url + "/api/chat",
            json=payload,
            timeout=30
        )
        if resp.status_code == 200:
            content = resp.json()["message"]["content"].strip()
            # Clean markdown if present
            if "```" in content:
                content = content.split("```")[1].strip()
                if content.startswith("bash"): content = content[4:].strip()
                if content.startswith("sh"): content = content[2:].strip()
            return content
        return f"echo 'Ollama Error: {resp.text}'"
    except Exception as e:
        return f"echo 'Ollama Connection Failed: {str(e)}'"

def generate_with_claude(prompt: str, system_prompt: str, api_key: str, model: str) -> str:
    """Generate command using Claude API."""
    try:
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        payload = {
            "model": model,
            "max_tokens": 200,
            "system": system_prompt,
            "messages": [{"role": "user", "content": prompt}]
        }
        response = requests.post(
            "https://api.anthropic.com/v1/messages", 
            headers=headers, 
            json=payload,
            timeout=10
        )
        if response.status_code != 200:
            return f"echo 'AI Error: {response.text}'"
        return response.json()['content'][0]['text'].strip()
    except Exception as e:
        return f"echo 'AI Connection Failed: {str(e)}'"

def generate_with_openrouter(prompt: str, system_prompt: str, api_key: str, model: str) -> str:
    """Generate command using OpenRouter."""
    try:
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "max_tokens": 200
        }
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=10
        )
        if response.status_code != 200:
            return f"echo 'OpenRouter Error: {response.text}'"
        content = response.json()['choices'][0]['message']['content'].strip()
        if "```" in content:
            content = content.split("```")[1].strip()
            if content.startswith("bash"): content = content[4:].strip()
            if content.startswith("sh"): content = content[2:].strip()
        return content
    except Exception as e:
        return f"echo 'OpenRouter Connection Failed: {str(e)}'"

def generate_with_custom(prompt: str, system_prompt: str, settings, model: str) -> str:
    """Generate command using custom API endpoint."""
    try:
        headers = {"Content-Type": "application/json"}
        if settings.custom_api_key:
            headers["Authorization"] = f"Bearer {settings.custom_api_key}"
        
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ]
        }
        response = requests.post(
            settings.custom_api_url,
            headers=headers,
            json=payload,
            timeout=settings.custom_api_timeout
        )
        if response.status_code != 200:
            return f"echo 'Custom API Error: {response.text}'"
        content = response.json()['choices'][0]['message']['content'].strip()
        if "```" in content:
            content = content.split("```")[1].strip()
            if content.startswith("bash"): content = content[4:].strip()
            if content.startswith("sh"): content = content[2:].strip()
        return content
    except Exception as e:
        return f"echo 'Custom API Connection Failed: {str(e)}'"

def generate_with_gemini(prompt: str, system_prompt: str, api_key: str) -> str:
    """Generate command using Gemini API."""
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key={api_key}"
        payload = {
            "contents": [{
                "parts": [
                    {"text": system_prompt},
                    {"text": prompt}
                ]
            }],
            "generationConfig": {
                "maxOutputTokens": 200
            }
        }
        response = requests.post(url, json=payload, timeout=10)
        if response.status_code != 200:
            return f"echo 'Gemini Error: {response.text}'"
        candidates = response.json().get("candidates", [])
        if candidates:
            content = candidates[0]["content"]["parts"][0]["text"].strip()
            if "```" in content:
                content = content.split("```")[1].strip()
                if content.startswith("bash"): content = content[4:].strip()
                if content.startswith("sh"): content = content[2:].strip()
            return content
        return "echo 'Gemini: No response generated'"
    except Exception as e:
        return f"echo 'Gemini Connection Failed: {str(e)}'"

def generate_ai_command(prompt: str, api_key: str = None) -> str:
    """Convert natural language to shell command using configured AI provider."""
    from apex_sentinel.core.config import settings
    
    system_prompt = (
        "You are an expert Linux security engineer. "
        "Convert the user's natural language request into a single, executable bash command. "
        "Output ONLY the raw command string. Do not use markdown, backticks, or explanations. "
        "If the request is malicious to the host system itself (like rm -rf /), return 'echo \"Error: Unsafe command blocked\"'."
    )
    
    # Determine provider (check setting, fallback to detection)
    provider = settings.ai_provider
    if not provider:
        # For sync context, we'll do a quick sync check for Ollama
        try:
            resp = requests.get(
                settings.ollama_base_url + "/api/tags", 
                timeout=1
            )
            if resp.status_code == 200 and resp.json().get("models"):
                provider = "ollama"
                # Persist auto-detection
                if provider != settings.ai_provider:
                    settings.ai_provider = provider
                    update_env('AI_PROVIDER', provider)
        except:
            pass
    
    if not provider:
        # Fallback priority
        if settings.claude_api_key:
            provider = "claude"
        elif settings.openrouter_api_key:
            provider = "openrouter"
        elif settings.custom_api_url and settings.custom_api_key:
            provider = "custom"
        elif settings.gemini_api_key:
            provider = "gemini"
        else:
            return "echo 'Error: No AI provider configured. Please set up an API key or enable Ollama.'"
    
    # Get model for provider with fallback to default
    model = settings.get_model(provider)
    if not model:
        return f"echo 'Error: No model configured for provider: {provider}'"
    
    # Route to appropriate provider
    if provider == "ollama":
        return generate_with_ollama(prompt, system_prompt, settings, model)
    elif provider == "claude":
        return generate_with_claude(prompt, system_prompt, settings.claude_api_key, model)
    elif provider == "openrouter":
        return generate_with_openrouter(prompt, system_prompt, settings.openrouter_api_key, model)
    elif provider == "custom":
        return generate_with_custom(prompt, system_prompt, settings, model)
    elif provider == "gemini":
        return generate_with_gemini(prompt, system_prompt, settings.gemini_api_key)
    else:
        return f"echo 'Error: Unknown AI provider: {provider}'"

def parse_nmap_output(target, output, timestamp):
    """Helper to extract vulns from nmap output."""
    new_vulns = []
    for line in output.splitlines():
        if '/tcp' in line and 'open' in line:
            parts = line.split()
            port = parts[0]
            service = parts[2] if len(parts) > 2 else 'unknown'
            
            new_vulns.append({
                'id': str(uuid.uuid4())[:8],
                'title': f"Open Port {port} ({service})",
                'severity': 'MEDIUM',
                'target': target,
                'description': f"Port {port} is open running {service}. Potential entry point.",
                'timestamp': timestamp
            })
    return new_vulns

# ====================================================================
# AI ORCHESTRATION LOGIC
# ====================================================================

class AutonomousMission:
    """
    The AI 'Brain' that orchestrates the attack flow.
    Delegates tasks between Recon, Analysis, and Execution phases.
    """
    def __init__(self, target, settings, shell_tool):
        self.target = target
        self.settings = settings
        self.shell_tool = shell_tool
        self.mission_id = str(uuid.uuid4())[:8]
        
    async def run(self):
        """Execute the full mission lifecycle."""
        print(f"[*] Starting Mission {self.mission_id} against {self.target}")
        
        # PHASE 1: RECONNAISSANCE (Delegated to Nmap)
        scan_output = await self._phase_recon()
        
        # PHASE 2: STRATEGIC ANALYSIS (Delegated to AI)
        attack_plan = self._phase_analyze(scan_output)
        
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
        nmap_cmd = self.settings.nmap_path if self.settings.nmap_path else 'nmap'
        
        if self.settings.tor_enabled:
            # Use Connect Scan (-sT) and No Ping (-Pn) for Tor compatibility
            cmd = f"{nmap_cmd} -sT -Pn -sV -T4 --open --proxies {self.settings.tor_socks_proxy} {self.target}"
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
        vulns = parse_nmap_output(self.target, output, scan_entry['timestamp'])
        VULNERABILITIES.extend(vulns)
        
        save_data() # Persist immediately
        return output

    def _phase_analyze(self, scan_output):
        """Ask AI to analyze open ports and suggest next steps."""
        
        prompt = (
            f"Target: {self.target}\n"
            f"Scan Results:\n{scan_output}\n\n"
            "Analyze these results. Identify potential vulnerabilities.\n"
            "Then, generate a JSON list of up to 3 specific shell commands to verify these vulnerabilities.\n"
            "Format: JSON ONLY. List of strings. Example: [\"curl -I http://target\", \"nc -zv target 22\"]\n"
            "Do not include explanations. Do not include markdown formatting."
        )

        # Determine provider
        provider = self.settings.ai_provider
        if not provider:
            # Quick sync check for Ollama
            try:
                resp = requests.get(
                    self.settings.ollama_base_url + "/api/tags", 
                    timeout=1
                )
                if resp.status_code == 200 and resp.json().get("models"):
                    provider = "ollama"
                    # Persist auto-detection
                    if provider != self.settings.ai_provider:
                        self.settings.ai_provider = provider
                        update_env('AI_PROVIDER', provider)
            except:
                pass
        
        if not provider:
            if self.settings.claude_api_key:
                provider = "claude"
            elif self.settings.openrouter_api_key:
                provider = "openrouter"
            elif self.settings.custom_api_url and self.settings.custom_api_key:
                provider = "custom"
            elif self.settings.gemini_api_key:
                provider = "gemini"
            else:
                return []

        # Route to appropriate provider
        try:
            if provider == "ollama":
                return self._analyze_with_ollama(prompt)
            elif provider == "claude":
                return self._analyze_with_claude(prompt)
            elif provider == "openrouter":
                return self._analyze_with_openrouter(prompt)
            elif provider == "custom":
                return self._analyze_with_custom(prompt)
            elif provider == "gemini":
                return self._analyze_with_gemini(prompt)
            else:
                print(f"Unknown AI provider: {provider}")
                return []
        except Exception as e:
            print(f"AI Analysis failed with {provider}: {e}")
            return []

    def _analyze_with_ollama(self, prompt: str) -> List[str]:
        """Use Ollama for analysis."""
        try:
            model = self.settings.get_model("ollama")
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": "You are a security automation engine. Output valid JSON only."},
                    {"role": "user", "content": prompt}
                ],
                "stream": False
            }
            resp = requests.post(
                self.settings.ollama_base_url + "/api/chat",
                json=payload,
                timeout=30
            )
            if resp.status_code == 200:
                content = resp.json()["message"]["content"].strip()
                return self._extract_json_list(content)
            return []
        except Exception as e:
            print(f"Ollama analysis failed: {e}")
            return []

    def _analyze_with_claude(self, prompt: str) -> List[str]:
        """Use Claude for analysis."""
        if not self.settings.claude_api_key:
            return []
        try:
            model = self.settings.get_model("claude")
            headers = {
                "x-api-key": self.settings.claude_api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json"
            }
            payload = {
                "model": model,
                "max_tokens": 500,
                "system": "You are a security automation engine. Output valid JSON only.",
                "messages": [{"role": "user", "content": prompt}]
            }
            response = requests.post(
                "https://api.anthropic.com/v1/messages", 
                headers=headers, 
                json=payload,
                timeout=20
            )
            if response.status_code == 200:
                content = response.json()['content'][0]['text'].strip()
                return self._extract_json_list(content)
            return []
        except Exception as e:
            print(f"Claude analysis failed: {e}")
            return []

    def _analyze_with_openrouter(self, prompt: str) -> List[str]:
        """Use OpenRouter for analysis."""
        if not self.settings.openrouter_api_key:
            return []
        try:
            model = self.settings.get_model("openrouter")
            headers = {
                "Authorization": f"Bearer {self.settings.openrouter_api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": "You are a security automation engine. Output valid JSON only."},
                    {"role": "user", "content": prompt}
                ],
                "max_tokens": 500
            }
            response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=20
            )
            if response.status_code == 200:
                content = response.json()['choices'][0]['message']['content'].strip()
                return self._extract_json_list(content)
            return []
        except Exception as e:
            print(f"OpenRouter analysis failed: {e}")
            return []

    def _analyze_with_custom(self, prompt: str) -> List[str]:
        """Use custom API for analysis."""
        if not self.settings.custom_api_url or not self.settings.custom_api_key:
            return []
        try:
            model = self.settings.get_model("custom")
            headers = {"Content-Type": "application/json"}
            if self.settings.custom_api_key:
                headers["Authorization"] = f"Bearer {self.settings.custom_api_key}"
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": "You are a security automation engine. Output valid JSON only."},
                    {"role": "user", "content": prompt}
                ]
            }
            response = requests.post(
                self.settings.custom_api_url,
                headers=headers,
                json=payload,
                timeout=self.settings.custom_api_timeout
            )
            if response.status_code == 200:
                content = response.json()['choices'][0]['message']['content'].strip()
                return self._extract_json_list(content)
            return []
        except Exception as e:
            print(f"Custom API analysis failed: {e}")
            return []

    def _analyze_with_gemini(self, prompt: str) -> List[str]:
        """Use Gemini for analysis."""
        if not self.settings.gemini_api_key:
            return []
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key={self.settings.gemini_api_key}"
            payload = {
                "contents": [{
                    "parts": [
                        {"text": "You are a security automation engine. Output valid JSON only."},
                        {"text": prompt}
                    ]
                }],
                "generationConfig": {
                    "maxOutputTokens": 500
                }
            }
            response = requests.post(url, json=payload, timeout=20)
            if response.status_code == 200:
                candidates = response.json().get("candidates", [])
                if candidates:
                    content = candidates[0]["content"]["parts"][0]["text"].strip()
                    return self._extract_json_list(content)
            return []
        except Exception as e:
            print(f"Gemini analysis failed: {e}")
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
            if self.settings.tor_enabled and not cmd.strip().startswith('proxychains'):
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


def create_app(settings):
    """Create Flask app with real endpoints."""
    
    app = Flask(__name__)
    CORS(app)
    app.config['JSON_SORT_KEYS'] = False
    
    # Initialize Shell Tool globally for the app context
    shell_tool = ShellTool()
    
    # Load persisted data
    load_data()
    
    # ====================================================================
    # SETTINGS ENDPOINTS
    # ====================================================================
    
    @app.route('/api/settings', methods=['GET'])
    def get_settings():
        """Get all current settings (excluding sensitive data)."""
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

        # Determine AI provider status
        ai_provider = settings.ai_provider
        ai_configured = settings.has_ai_configured or bool(settings.custom_api_url)
        
        # Check if Ollama is reachable if that's the selected provider
        ollama_reachable = None
        if ai_provider == "ollama":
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
            'tools': registry.list_tools(),
            'details': {
                'shell': {
                    'available': True,
                    'description': 'Execute shell commands'
                },
                'nmap': {
                    'available': settings.has_nmap,
                    'description': 'Network mapper - scan open ports and services'
                },
                'metasploit': {
                    'available': settings.metasploit_enabled,
                    'description': 'Exploitation framework'
                },
                'nuclei': {
                    'available': settings.has_nuclei,
                    'description': 'Vulnerability scanner'
                },
                'subfinder': {
                    'available': True,
                    'description': 'Subdomain enumeration'
                },
                'httpx': {
                    'available': True,
                    'description': 'HTTP toolkit'
                },
                'skipfish': {
                    'available': True,
                    'description': 'Web application scanner'
                }
            }
        })

    @app.route('/api/tools/execute', methods=['POST'])
    def execute_tool():
        """Execute a registered tool."""
        from apex_sentinel.tools.registry import registry
        data = request.get_json()
        tool_name = data.get('tool')
        args = data.get('args', [])
        
        tool = registry.get(tool_name)
        if not tool:
            return jsonify({'error': 'Tool not found'}), 404
        
        # Execute the tool with provided arguments
        result = tool.execute(*args)
        return jsonify(result)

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
            if not settings.has_ai_configured and not settings.custom_api_url:
                return jsonify({
                    'error': 'AI API Key or Custom URL not configured. Go to Settings.'
                })
            
            natural_query = command[3:].strip()
            # Generate the real command
            real_command = generate_ai_command(natural_query, settings.claude_api_key or "")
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
            
            # Parse Vulns (specifically for nmap)
            if cmd_base == 'nmap':
                vulns = parse_nmap_output(target, result.get('stdout', ''), timestamp)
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
    def nmap_scan():
        """Run Nmap scan."""
        data = request.get_json()
        target = data.get('target')
        
        if not target:
            return jsonify({'error': 'Target required'}), 400
        
        if not settings.has_nmap:
            return jsonify({
                'success': False,
                'error': 'Nmap not installed. Install with: sudo apt-get install nmap',
                'tool': 'nmap',
                'target': target
            })
        
        try:
            cmd_args = [settings.nmap_path]
            
            if settings.tor_enabled:
                # Enforce Tor settings: Connect scan, No ping, Proxy
                cmd_args.extend(['-sT', '-Pn', '--proxies', settings.tor_socks_proxy])
            
            cmd_args.extend(['-sV', '-T4', '--open', target])
            
            result = subprocess.run(
                cmd_args,
                capture_output=True,
                text=True,
                timeout=settings.nmap_timeout
            )
            
            success = result.returncode == 0
            output = result.stdout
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

            # 2. Parse for Vulnerabilities (Use Helper)
            if success:
                vulns = parse_nmap_output(target, output, timestamp)
                VULNERABILITIES.extend(vulns)
            
            save_data()
            return jsonify({
                'success': success,
                'tool': 'nmap',
                'target': target,
                'output': output,
                'timestamp': timestamp,
            })
        except subprocess.TimeoutExpired:
            return jsonify({
                'success': False,
                'error': f'Nmap scan timed out after {settings.nmap_timeout}s',
                'tool': 'nmap',
                'target': target
            })
        except Exception as e:
            return jsonify({
                'success': False,
                'error': str(e),
                'tool': 'nmap',
                'target': target
            })
    
    @app.route('/api/scan/ai', methods=['POST'])
    def ai_scan():
        """Run AI-powered Autonomous Mission."""
        data = request.get_json()
        target = data.get('target')
        
        if not target:
            return jsonify({'error': 'Target required'}), 400
        
        if not settings.has_ai_configured and not settings.custom_api_url:
            return jsonify({
                'success': False,
                'error': 'AI API not configured. Set CLAUDE_API_KEY or Custom URL in settings.',
                'tool': 'ai_scanner'
            })
        
        # Start Mission in Background Thread
        def run_async_mission():
            # Create new event loop for this thread
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            mission = AutonomousMission(target, settings, shell_tool)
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
            'ai_configured': settings.has_ai_configured or bool(settings.custom_api_url),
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
    from apex_sentinel.core.config import settings
    app = create_app(settings)
    app.run(debug=settings.flask_debug, host=settings.flask_host, port=settings.flask_port)
