"""
Apex Sentinel Web API - Real Implementation
"""

from flask import Flask, jsonify, request, render_template_string
from flask_cors import CORS
from pathlib import Path
import json
from datetime import datetime
from typing import Dict, Any
import asyncio
import subprocess
from apex_sentinel.tools.shell import ShellTool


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
            print(f"Claude API key set (length: {len(data['claude_api_key'])})")
        
        if 'openrouter_api_key' in data:
            settings.openrouter_api_key = data['openrouter_api_key']
        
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
        """Execute shell command."""
        data = request.get_json()
        command = data.get('command')
        
        if not command:
            return jsonify({'error': 'Command required'}), 400
            
        # Execute using the persistent shell tool
        result = await shell_tool.execute(command)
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
        return render_template_string(DASHBOARD_HTML)
    
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({'error': 'Endpoint not found'}), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        return jsonify({'error': 'Internal server error'}), 500
    
    return app


DASHBOARD_HTML = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Apex Sentinel</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/axios/dist/axios.min.js"></script>
    <style>
        .scrollbar-hide::-webkit-scrollbar { display: none; }
        .terminal-cursor::after { content: "▋"; animation: blink 1s step-start infinite; }
        @keyframes blink { 50% { opacity: 0; } }
    </style>
</head>
<body class="bg-gray-900 text-white h-screen flex flex-col">
    <div id="app" class="flex-1 flex flex-col">
        <nav class="bg-gray-800 border-b border-gray-700 p-4">
            <div class="max-w-7xl mx-auto flex justify-between items-center">
                <h1 class="text-2xl font-bold text-red-500">⚔️ Apex Sentinel</h1>
                <div class="flex gap-4">
                    <button onclick="switchTab('dashboard')" class="px-4 py-2 bg-gray-700 hover:bg-gray-600 rounded">Dashboard</button>
                    <button onclick="switchTab('terminal')" class="px-4 py-2 bg-red-600 hover:bg-red-700 rounded">Terminal</button>
                    <button onclick="switchTab('settings')" class="px-4 py-2 bg-gray-700 hover:bg-gray-600 rounded">Settings</button>
                </div>
            </div>
        </nav>

        <!-- Dashboard Tab -->
        <div id="dashboard-tab" class="tab-content p-6 hidden">
            <div class="max-w-7xl mx-auto">
                <h2 class="text-3xl font-bold mb-6">System Status</h2>
                <div class="grid grid-cols-4 gap-4">
                    <div class="bg-gray-800 p-6 rounded border border-gray-700">
                        <p class="text-gray-400 text-sm">AI Configured</p>
                        <p id="ai-status" class="text-3xl font-bold text-red-500">❌</p>
                    </div>
                    <div class="bg-gray-800 p-6 rounded border border-gray-700">
                        <p class="text-gray-400 text-sm">Nmap Available</p>
                        <p id="nmap-status" class="text-3xl font-bold text-red-500">❌</p>
                    </div>
                    <div class="bg-gray-800 p-6 rounded border border-gray-700">
                        <p class="text-gray-400 text-sm">Status</p>
                        <p class="text-3xl font-bold text-green-500">✓ Running</p>
                    </div>
                    <div class="bg-gray-800 p-6 rounded border border-gray-700">
                        <p class="text-gray-400 text-sm">Tools Ready</p>
                        <p id="tools-count" class="text-3xl font-bold text-blue-500">0</p>
                    </div>
                </div>
            </div>
        </div>

        <!-- Terminal Tab -->
        <div id="terminal-tab" class="tab-content flex-1 p-6 flex flex-col">
            <div class="max-w-7xl mx-auto w-full flex-1 flex flex-col">
                <div class="flex justify-between items-end mb-2">
                    <h2 class="text-xl font-bold text-gray-400">Interactive Shell</h2>
                    <div class="text-xs text-gray-500">Connected: root@apex-sentinel</div>
                </div>
                
                <!-- Terminal Window -->
                <div class="flex-1 bg-black border border-gray-700 rounded-t p-4 font-mono text-sm overflow-y-auto" id="terminal-output" onclick="document.getElementById('cmd-input').focus()">
                    <div class="text-green-500 mb-2">Apex Sentinel Shell v1.0.0 initialized...</div>
                    <div class="text-gray-500 mb-4">Type commands directly. Use 'nmap <target>' for scanning.</div>
                    <div id="history"></div>
                </div>
                
                <!-- Input Line -->
                <div class="bg-gray-800 p-2 border border-t-0 border-gray-700 rounded-b flex items-center">
                    <span id="prompt-cwd" class="text-green-500 font-mono mr-2">/app $</span>
                    <input type="text" id="cmd-input" class="flex-1 bg-transparent border-none text-white font-mono focus:ring-0 focus:outline-none" autocomplete="off" spellcheck="false">
                </div>

                <!-- Quick Actions -->
                <div class="mt-4 grid grid-cols-4 gap-4">
                    <button onclick="insertCmd('nmap -sV -T4 ')" class="px-3 py-2 bg-gray-800 hover:bg-gray-700 rounded text-sm font-mono text-left border border-gray-700">>> nmap scan</button>
                    <button onclick="insertCmd('ps aux')" class="px-3 py-2 bg-gray-800 hover:bg-gray-700 rounded text-sm font-mono text-left border border-gray-700">>> ps aux</button>
                    <button onclick="insertCmd('netstat -tuln')" class="px-3 py-2 bg-gray-800 hover:bg-gray-700 rounded text-sm font-mono text-left border border-gray-700">>> netstat</button>
                    <button onclick="insertCmd('cat /etc/os-release')" class="px-3 py-2 bg-gray-800 hover:bg-gray-700 rounded text-sm font-mono text-left border border-gray-700">>> os info</button>
                </div>
            </div>
        </div>

        <!-- Settings Tab -->
        <div id="settings-tab" class="tab-content p-6 hidden">
            <div class="max-w-2xl mx-auto">
                <h2 class="text-3xl font-bold mb-6">Settings</h2>
                <div class="bg-gray-800 p-6 rounded border border-gray-700 mb-6">
                    <h3 class="text-xl font-bold mb-4">Configure AI API</h3>
                    <input type="password" id="claude-key" placeholder="Claude API Key" class="w-full px-4 py-2 bg-gray-700 border border-gray-600 rounded mb-2">
                    <button onclick="saveAISettings()" class="px-6 py-2 bg-green-600 hover:bg-green-700 rounded font-bold">Save API Key</button>
                </div>
                <div class="bg-gray-800 p-6 rounded border border-gray-700">
                    <h3 class="text-xl font-bold mb-4">Tools</h3>
                    <label class="flex items-center mb-3">
                        <input type="checkbox" id="nmap-enabled" class="mr-3 w-4 h-4">
                        <span>Enable Nmap</span>
                    </label>
                    <button onclick="saveToolSettings()" class="px-6 py-2 bg-green-600 hover:bg-green-700 rounded font-bold">Save Tools</button>
                </div>
            </div>
        </div>
    </div>

    <script>
        // Initialize
        loadSettings();
        switchTab('terminal'); // Default to terminal
        
        const input = document.getElementById('cmd-input');
        const output = document.getElementById('terminal-output');
        const historyDiv = document.getElementById('history');
        const promptCwd = document.getElementById('prompt-cwd');
        
        let currentCwd = '/app';

        // Focus input on load
        input.focus();

        // Handle Command Input
        input.addEventListener('keydown', async function(e) {
            if (e.key === 'Enter') {
                const cmd = this.value;
                if (!cmd.trim()) return;
                
                // Add command to history
                addToHistory(cmd, true);
                this.value = '';
                
                // Scroll to bottom
                output.scrollTop = output.scrollHeight;

                try {
                    const response = await axios.post('/api/terminal', { command: cmd });
                    const result = response.data;
                    
                    if (result.stdout) addToHistory(result.stdout, false, 'text-gray-300');
                    if (result.stderr) addToHistory(result.stderr, false, 'text-red-400');
                    if (result.error) addToHistory(result.error, false, 'text-red-500 font-bold');
                    
                    // Update CWD
                    if (result.cwd) {
                        currentCwd = result.cwd;
                        // Shorten path for prompt if needed
                        const displayPath = result.cwd.split('/').pop() || '/';
                        promptCwd.textContent = `${displayPath} $`;
                    }
                } catch (error) {
                    addToHistory(`Error: ${error.message}`, false, 'text-red-500');
                }
                
                output.scrollTop = output.scrollHeight;
            }
        });

        function addToHistory(text, isCommand, colorClass = 'text-gray-300') {
            const div = document.createElement('div');
            if (isCommand) {
                div.className = 'mt-2 text-white font-bold';
                div.innerHTML = `<span class="text-green-500 mr-2">${promptCwd.textContent}</span>${text}`;
            } else {
                div.className = `whitespace-pre-wrap ${colorClass}`;
                div.textContent = text;
            }
            historyDiv.appendChild(div);
        }

        function insertCmd(cmd) {
            input.value = cmd;
            input.focus();
        }

        function switchTab(tab) {
            document.querySelectorAll('.tab-content').forEach(el => el.classList.add('hidden'));
            document.getElementById(tab + '-tab').classList.remove('hidden');
        }

        async function loadSettings() {
            try {
                const response = await axios.get('/api/settings');
                const data = response.data;
                document.getElementById('ai-status').textContent = data.ai.claude_configured ? '✅' : '❌';
                document.getElementById('nmap-status').textContent = data.tools.nmap_available ? '✅' : '❌';
                const toolsResponse = await axios.get('/api/tools');
                document.getElementById('tools-count').textContent = Object.keys(toolsResponse.data.available).length;
            } catch (error) {
                console.error('Error loading settings:', error);
            }
        }

        async function saveAISettings() {
            const key = document.getElementById('claude-key').value;
            if (!key) { alert('Enter API key'); return; }
            try {
                await axios.post('/api/settings/ai', { claude_api_key: key });
                alert('Saved!');
                loadSettings();
            } catch (error) { alert('Error: ' + error.message); }
        }

        async function saveToolSettings() {
            try {
                await axios.post('/api/settings/tools', {
                    nmap_enabled: document.getElementById('nmap-enabled').checked
                });
                alert('Saved!');
                loadSettings();
            } catch (error) { alert('Error: ' + error.message); }
        }
    </script>
</body>
</html>'''


if __name__ == '__main__':
    from apex_sentinel.core.config import settings
    app = create_app(settings)
    app.run(debug=settings.flask_debug, host=settings.flask_host, port=settings.flask_port)
