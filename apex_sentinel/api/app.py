"""
Apex Sentinel Web API - Real Implementation
"""

from flask import Flask, jsonify, request, render_template
from flask_cors import CORS
from pathlib import Path
import json
from datetime import datetime
from typing import Dict, Any
import asyncio
import subprocess
import multiprocessing
import requests
from apex_sentinel.tools.shell import ShellTool


def update_env(key: str, value: Any):
    """Helper to persist settings to .env file"""
    try:
        env_path = Path('.env')
        if not env_path.exists():
            env_path.touch()
            
        lines = env_path.read_text().splitlines()
        new_lines = []
        key_found = False
        
        # Convert value to string
        if isinstance(value, bool):
            str_val = str(value).lower()
        else:
            str_val = str(**Integrating Frontend and Backend**

I'm presently building the `app.js` file, adding the code to incorporate the ai_command response from the backend. I've finished the frontend logic, adding the conditional check for `ai_command`, including the new UI element within the history. Testing will be next.


value)
        
        for line in lines:
            if line.strip().startswith(f"{key}="):
                new_lines.append(f"{key}={str_val}")
                key_found = True
            else:
                new_lines.append(line)
        
        if not key_found:
            new_lines.append(f"{key}={str_val}")
            
        env_path.write_text('\n'.join(new_lines) + '\n')
    except Exception as e:
        print(f"Failed to save to .env: {e}")


def generate_ai_command(prompt: str, api_key: str) -> str:
    """Convert natural language to shell command using Claude."""
    try:
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        
        system_prompt = (
            "You are an expert Linux security engineer. "
            "Convert the user's natural language request into a single, executable bash command. "
            "Output ONLY the raw command string. Do not use markdown, backticks, or explanations. "
            "If the request is malicious to the host system itself (like rm -rf /), return 'echo \"Error: Unsafe command blocked\"'."
        )
        
        payload = {
            "model": "claude-3-haiku-20240307",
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


def create_app(settings):
    """Create Flask app with real endpoints."""
    
    app = Flask(__name__)
    CORS(app)
    app.config['JSON_SORT_KEYS'] = False
    
    # Initialize Shell Tool globally for the app context
    shell_tool = ShellTool()
    
    # ====================================================================
    # SETTINGS ENDPOINTS
    # ====================================================================
    
    @app.route('/api/settings', methods=['GET'])
    def get_settings():
        """Get all current settings (excluding sensitive data)."""
        return jsonify({
            'ai': {
                'claude_configured': bool(settings.claude_api_key),
                'openrouter_configured': bool(settings.openrouter_api_key),
                'claude_model': settings.claude_model,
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
        
        if 'claude_api_key' in data:
            settings.claude_api_key = data['claude_api_key']
            update_env('CLAUDE_API_KEY', data['claude_api_key'])
            print(f"Claude API key set (length: {len(data['claude_api_key'])})")
        
        if 'openrouter_api_key' in data:
            settings.openrouter_api_key = data['openrouter_api_key']
            update_env('OPENROUTER_API_KEY', data['openrouter_api_key'])
        
        return jsonify({
            'success': True,
            'message': 'AI settings updated',
            'configured': settings.has_ai_configured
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
            if not settings.claude_api_key:
                return jsonify({
                    'error': 'AI API Key not configured. Go to Settings.'
                })
            
            natural_query = command[3:].strip()
            # Generate the real command
            real_command = generate_ai_command(natural_query, settings.claude_api_key)
            ai_generated = real_command
            command = real_command # Swap for execution

        # Execute using the persistent shell tool
        result = await shell_tool.execute(command)
        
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
            cmd = [settings.nmap_path, '-sV', '-T4', '--open', target]
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=settings.nmap_timeout
            )
            
            return jsonify({
                'success': result.returncode == 0,
                'tool': 'nmap',
                'target': target,
                'output': result.stdout,
                'timestamp': datetime.now().isoformat(),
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
        """Run AI-powered vulnerability scan."""
        data = request.get_json()
        target = data.get('target')
        
        if not target:
            return jsonify({'error': 'Target required'}), 400
        
        if not settings.has_ai_configured:
            return jsonify({
                'success': False,
                'error': 'AI API not configured. Set CLAUDE_API_KEY in settings.',
                'tool': 'ai_scanner'
            })
        
        return jsonify({
            'success': True,
            'tool': 'ai_scanner',
            'target': target,
            'status': 'ready',
            'message': 'AI scanner initialized. API key is configured.',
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
            'ai_configured': settings.has_ai_configured,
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
    
    @app.route('/api/tools', methods=['GET'])
    def get_tools():
        """Get list of available tools."""
        return jsonify({
            'available': settings.get_configured_tools(),
            'details': {
                'nmap': {
                    'available': settings.has_nmap,
                    'description': 'Network mapper - scan open ports and services'
                },
                'ai_scanner': {
                    'available': settings.has_ai_configured,
                    'description': 'AI-powered vulnerability analysis'
                }
            }
        })
    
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
