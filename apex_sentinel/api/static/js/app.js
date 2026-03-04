// Global State
let autoScrollEnabled = true;
let scanTimerInterval;

// Initialization
document.addEventListener('DOMContentLoaded', function() {
    console.log("Apex Sentinel UI Initialized - NO AUTH MODE");
    
    // Clear legacy tokens and modals
    localStorage.removeItem('apex_token');
    const modal = document.getElementById('login-modal');
    if (modal) modal.remove();
    
    // Initial Loads
    loadDashboardStats();
    loadToolCatalog();
    
    // Start Pollers
    setInterval(updateSystemResources, 2000);
    setInterval(loadDashboardStats, 5000); // Poll stats
    
    // Initialize Lucide icons if available
    if (typeof lucide !== 'undefined') lucide.createIcons();

    // Bind Events
    const btnScan = document.getElementById('btn-start-scan');
    if (btnScan) btnScan.addEventListener('click', startScan);

    const cmdInput = document.getElementById('cmd-input');
    if (cmdInput) cmdInput.addEventListener('keydown', handleTerminalInput);
    
    // Setup Tabs
    setupTabs();
});

function setupTabs() {
    // Default to dashboard
    switchTab('dashboard');
}

// Navigation
function switchTab(tabId) {
    // Hide all tabs
    document.querySelectorAll('.tab-content').forEach(el => el.classList.add('hidden'));
    // Show selected
    const target = document.getElementById(tabId + '-tab');
    if (target) {
        target.classList.remove('hidden');
    } else {
        // Fallback for simple ID match if -tab convention isn't used for everything
        const simple = document.getElementById(tabId);
        if (simple) simple.classList.remove('hidden');
    }

    // Update Nav State
    document.querySelectorAll('.nav-btn').forEach(btn => {
        btn.classList.remove('bg-gray-700', 'text-white');
        btn.classList.add('text-gray-300');
        if (btn.getAttribute('onclick') && btn.getAttribute('onclick').includes(tabId)) {
            btn.classList.add('bg-gray-700', 'text-white');
            btn.classList.remove('text-gray-300');
        }
    });

    // Load data specific to tab
    if (tabId === 'scan-results') loadScanHistory();
    if (tabId === 'vulnerabilities') loadVulnerabilities();
    if (tabId === 'reports') loadReports();
    if (tabId === 'settings') loadAISettings();
}

// Mission Control
async function startScan() {
    const targetInput = document.getElementById('scan-target');
    const target = targetInput ? targetInput.value : '';
    
    if (!target) { alert("Please enter a target."); return; }

    const isAuto = document.getElementById('auto-mode-checkbox') ? document.getElementById('auto-mode-checkbox').checked : false;
    const endpoint = '/missions/'; // Use the FastAPI endpoint
    const body = {
        target: target,
        description: isAuto ? "AI Autonomous Scan" : "Standard Nmap Scan",
        selected_tools: isAuto ? ["all"] : ["nmap"],
        mode: "docker"
    };

    const btnStart = document.getElementById('btn-start-scan');
    if (btnStart) {
        btnStart.disabled = true;
        btnStart.innerText = "Starting...";
    }

    try {
        const response = await fetch(endpoint, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body)
        });
        
        const data = await response.json();
        const missionId = data.mission_id;

        if (missionId) {
            if (btnStart) {
                btnStart.innerText = "Scanning...";
                // Re-enable button after a delay
                setTimeout(() => { 
                    btnStart.disabled = false; 
                    btnStart.innerText = "Start Scan"; 
                }, 2000);
            }
            
            // Switch to terminal to show feedback
            switchTab('terminal');
            addTerminalLine("System", `Mission ${missionId} started against ${target}`, "success");
            
            // Connect WebSocket for real-time logs
            if (typeof setupMissionWebSocket === 'function') {
                setupMissionWebSocket(missionId);
            }
            
            loadDashboardStats();
        } else {
            alert("Scan failed: " + (data.error || "Unknown error"));
            if (btnStart) {
                btnStart.disabled = false;
                btnStart.innerText = "Start Scan";
            }
        }
    } catch (error) {
        console.error("Start scan failed:", error);
        alert("Failed to start scan.");
        if (btnStart) {
            btnStart.disabled = false;
            btnStart.innerText = "Start Scan";
        }
    }
}

// Terminal Logic
async function handleTerminalInput(e) {
    if (e.key === 'Enter') {
        const cmd = this.value.trim();
        if (!cmd) return;
        
        this.value = '';
        addTerminalLine("USER", "root@apex:~# " + cmd, "user-cmd");
        
        // Handle local clear
        if (cmd === 'clear') {
            document.getElementById('terminal-output').innerHTML = '';
            return;
        }

        try {
            // Need mission ID context for terminal commands usually, 
            // but for now we assume a global or last active mission context if available,
            // or a generic endpoint. The current server implementation requires a mission_id.
            // We'll assume the UI tracks `currentMissionId` globally.
            
            let endpoint = '/api/terminal'; // Fallback
            if (window.currentMissionId) {
                endpoint = `/missions/${window.currentMissionId}/command`;
            }

            const response = await fetch(endpoint, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ command: cmd })
            });
            
            const data = await response.json();
            
            if (data.ai_command) {
                addTerminalLine("AI", `Generated Command: ${data.ai_command}`, "ai-cmd");
            }
            
            if (data.stdout) addTerminalLine("Output", data.stdout, "output");
            if (data.stderr) addTerminalLine("Error", data.stderr, "error");
            if (data.error) addTerminalLine("System", data.error, "error");
            if (data.status === "executed" && data.output) addTerminalLine("Result", data.output, "output");
            
            // Handle AI Suggestion
            if (data.suggested_fix) {
                addTerminalLine("AI", `Suggestion: ${data.suggested_fix}`, "ai-cmd");
                
                // Create clickable link for fix
                const fixContainer = document.createElement('div');
                fixContainer.className = "ml-4 mt-1";
                const fixLink = document.createElement('a');
                fixLink.href = "#";
                fixLink.className = "text-xs text-blue-400 hover:underline";
                fixLink.innerText = "[Use this command]";
                fixLink.onclick = (e) => { e.preventDefault(); insertCmd(data.suggested_fix); };
                fixContainer.appendChild(fixLink);
                
                document.getElementById('terminal-output').appendChild(fixContainer);
            }
            
        } catch (err) {
            addTerminalLine("System", "Connection error.", "error");
        }
    }
}

function addTerminalLine(level, message, styleType) {
    const container = document.getElementById('terminal-output');
    if (!container) return;
    
    const entry = document.createElement('div');
    entry.className = 'mb-1 font-mono break-words whitespace-pre-wrap';
    
    let colorClass = 'text-gray-300';
    if (styleType === 'user-cmd') colorClass = 'text-white font-bold';
    if (styleType === 'ai-cmd') colorClass = 'text-purple-400';
    if (styleType === 'error') colorClass = 'text-red-500';
    if (styleType === 'success') colorClass = 'text-green-500';
    if (styleType === 'info') colorClass = 'text-blue-400';
    if (styleType === 'output') colorClass = 'text-gray-400';
    
    entry.innerHTML = `<span class="${colorClass}">[${level}] ${message}</span>`;
    container.appendChild(entry);
    container.scrollTop = container.scrollHeight;
}

function clearTerminal() {
    const container = document.getElementById('terminal-output');
    if (container) container.innerHTML = '';
}

function insertCmd(cmd) {
    const input = document.getElementById('cmd-input');
    if (input) {
        input.value = cmd;
        input.focus();
    }
}

// Data Loading
async function loadDashboardStats() {
    try {
        const response = await fetch('/api/dashboard/summary');
        if (!response.ok) return;
        const data = await response.json();
        
        // Update AI Status
        const aiStatus = document.getElementById('ai-status');
        if (aiStatus) {
            if (data.ai && data.ai.provider) {
                // Provider is set - show it with checkmark
                let statusText = data.ai.provider + ' ✅';
                // Special case: Ollama selected but not reachable
                if (data.ai.provider === 'ollama' && data.ai.ollama_reachable === false) {
                    statusText = 'Ollama ❌ (offline)';
                }
                aiStatus.innerText = statusText;
                aiStatus.className = 'text-2xl font-bold mt-2';
                if (data.ai.provider === 'ollama' && data.ai.ollama_reachable) {
                    aiStatus.classList.add('text-green-500');
                } else if (data.ai.provider && (!data.ai.ollama_reachable || data.ai.ollama_reachable === null)) {
                    aiStatus.classList.add('text-blue-500');
                } else {
                    aiStatus.classList.add('text-yellow-500');
                }
            } else if (data.ai && data.ai.configured) {
                // API keys configured but no provider selected (will auto-detect)
                aiStatus.innerText = 'Auto-detect ✅';
                aiStatus.className = 'text-2xl font-bold mt-2 text-yellow-500';
            } else {
                // Not configured
                aiStatus.innerText = 'Not configured ❌';
                aiStatus.className = 'text-2xl font-bold mt-2 text-red-500';
            }
        }
        
        // Update Nmap Status (keep existing logic)
        const nmapStatus = document.getElementById('nmap-status');
        if (nmapStatus) {
            // You could enhance this by checking if nmap is actually available
            nmapStatus.innerText = '✅';
            nmapStatus.className = 'text-2xl font-bold mt-2 text-green-500';
        }

        // Update Tools Count (scans count)
        const toolsCount = document.getElementById('tools-count');
        if (toolsCount && data.stats) {
            toolsCount.innerText = data.stats.total_scans;
        }
        
    } catch (e) { 
        console.error('Failed to load dashboard stats:', e); 
    }
}

async function updateSystemResources() {
    try {
        const response = await fetch('/api/resources');
        const data = await response.json();
        
        const cpuText = document.getElementById('cpu-text');
        const cpuBar = document.getElementById('cpu-bar');
        if (cpuText) cpuText.innerText = data.cpu + "%";
        if (cpuBar) cpuBar.style.width = data.cpu + "%";
        
        const memText = document.getElementById('mem-text');
        const memBar = document.getElementById('mem-bar');
        if (memText) memText.innerText = data.memory + "%";
        if (memBar) memBar.style.width = data.memory + "%";
    } catch (e) {}
}

async function loadScanHistory() {
    try {
        const response = await fetch('/api/scans');
        const scans = await response.json();
        const tbody = document.getElementById('scan-results-body');
        if (!tbody) return;
        
        tbody.innerHTML = '';
        scans.forEach(scan => {
            const row = document.createElement('tr');
            row.className = 'border-b border-gray-700 hover:bg-gray-800';
            row.innerHTML = `
                <td class="px-4 py-3">${new Date(scan.timestamp).toLocaleString()}</td>
                <td class="px-4 py-3 font-medium text-white">${scan.target}</td>
                <td class="px-4 py-3"><span class="bg-gray-700 px-2 py-1 rounded text-xs">${scan.tool}</span></td>
                <td class="px-4 py-3">
                    <span class="${scan.status === 'Completed' ? 'text-green-500' : 'text-red-500'}">
                        ${scan.status}
                    </span>
                </td>
                <td class="px-4 py-3 text-right">
                    <button class="text-blue-400 hover:text-blue-300 text-xs" onclick="viewScanOutput('${scan.id}')">View</button>
                </td>
            `;
            tbody.appendChild(row);
        });
    } catch (e) { console.error(e); }
}

async function loadVulnerabilities() {
    try {
        const response = await fetch('/api/vulnerabilities');
        const vulns = await response.json();
        const list = document.getElementById('vuln-list');
        if (!list) return;
        
        list.innerHTML = '';
        vulns.forEach(v => {
            const item = document.createElement('div');
            item.className = 'bg-gray-800 p-4 rounded border border-gray-700 mb-4';
            let color = 'text-green-500';
            if (v.severity === 'HIGH') color = 'text-red-500';
            if (v.severity === 'MEDIUM') color = 'text-yellow-500';
            
            item.innerHTML = `
                <div class="flex justify-between items-start">
                    <div>
                        <h3 class="font-bold text-white">${v.title}</h3>
                        <p class="text-sm text-gray-400 mt-1">${v.description}</p>
                        <div class="mt-2 text-xs text-gray-500">Target: ${v.target} | ${new Date(v.timestamp).toLocaleString()}</div>
                    </div>
                    <span class="${color} font-bold border border-current px-2 py-1 rounded text-xs">${v.severity}</span>
                </div>
            `;
            list.appendChild(item);
        });
    } catch (e) { console.error(e); }
}

async function loadReports() {
    try {
        const response = await fetch('/api/reports');
        const reports = await response.json();
        const list = document.getElementById('reports-list');
        if (!list) return;
        
        list.innerHTML = '';
        
        // Add Search/Filter Header if not present
        if (!document.getElementById('report-filter')) {
            const filterDiv = document.createElement('div');
            filterDiv.className = "mb-4 flex gap-2";
            filterDiv.innerHTML = `
                <input type="text" id="report-filter" placeholder="Search reports..." class="bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white flex-1">
                <select id="report-sort" class="bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white">
                    <option value="date">Date</option>
                    <option value="risk">Risk Score</option>
                </select>
            `;
            list.parentNode.insertBefore(filterDiv, list);
            
            // Bind events
            document.getElementById('report-filter').onkeyup = () => loadReports(); // Simple re-render trigger (inefficient but works for now)
        }

        const filterText = document.getElementById('report-filter') ? document.getElementById('report-filter').value.toLowerCase() : "";

        reports.filter(r => r.target.toLowerCase().includes(filterText) || r.id.includes(filterText)).forEach(r => {
            const item = document.createElement('div');
            item.className = 'bg-gray-800 p-4 rounded border border-gray-700 mb-3 hover:bg-gray-750 transition-colors';
            
            // Risk Color
            let riskColor = "text-green-500";
            if (r.risk_score < 60) riskColor = "text-red-500";
            else if (r.risk_score < 80) riskColor = "text-yellow-500";
            else if (r.risk_score < 90) riskColor = "text-blue-400";

            item.innerHTML = `
                <div class="flex justify-between items-center">
                    <div class="flex items-center gap-4">
                        <div class="text-center px-3 py-1 bg-gray-900 rounded border border-gray-700">
                            <span class="block text-xs text-gray-500">SCORE</span>
                            <span class="block text-xl font-bold ${riskColor}">${r.risk_score}</span>
                        </div>
                        <div>
                            <h3 class="font-bold text-white text-lg">${r.target}</h3>
                            <div class="flex gap-3 text-xs text-gray-400 mt-1">
                                <span><i data-lucide="calendar" class="w-3 h-3 inline mr-1"></i>${new Date(r.timestamp).toLocaleDateString()}</span>
                                <span><i data-lucide="shield-alert" class="w-3 h-3 inline mr-1"></i>${r.vuln_count} Issues</span>
                                <span class="${r.status === 'running' ? 'text-blue-400 animate-pulse' : ''}">${r.status.toUpperCase()}</span>
                            </div>
                        </div>
                    </div>
                    <div class="flex gap-2">
                        <button onclick="viewScanOutput('${r.id}')" class="bg-blue-600 hover:bg-blue-700 text-white px-3 py-2 rounded text-sm font-medium transition-colors">View Details</button>
                        <a href="/api/reports/${r.id}/export?format=html" target="_blank" class="bg-gray-700 hover:bg-gray-600 text-white px-3 py-2 rounded text-sm font-medium transition-colors"><i data-lucide="download" class="w-4 h-4"></i></a>
                    </div>
                </div>
            `;
            list.appendChild(item);
        });
        if (typeof lucide !== 'undefined') lucide.createIcons();
    } catch (e) { console.error(e); }
}

// Settings

async function loadAISettings() {
    try {
        const response = await fetch('/api/settings');
        if (!response.ok) return;
        const data = await response.json();
        window.currentAIConfig = data.ai || data;
        
        renderAISettings(window.currentAIConfig);
    } catch (e) { 
        console.error('Failed to load AI settings:', e); 
    }
}

function renderAISettings(config) {
    // Find or create wrapper
    let wrapper = document.getElementById('ai-settings-wrapper');
    if (!wrapper) {
        // Try to replace existing form content if present
        const oldSelect = document.getElementById('ai-provider');
        if (oldSelect) {
            const parent = oldSelect.closest('form') || oldSelect.parentElement.parentElement;
            parent.innerHTML = '<div id="ai-settings-wrapper"></div>';
            wrapper = document.getElementById('ai-settings-wrapper');
        } else {
            // Fallback: append to settings tab
            const tab = document.getElementById('settings-tab');
            if (tab) {
                wrapper = document.createElement('div');
                wrapper.id = 'ai-settings-wrapper';
                tab.appendChild(wrapper);
            } else return;
        }
    }
    
    const providers = [
        { id: 'ollama', name: 'Ollama (Local)', icon: 'cpu' },
        { id: 'openrouter', name: 'OpenRouter', icon: 'globe' },
        { id: 'claude', name: 'Anthropic Claude', icon: 'message-square' },
        { id: 'gemini', name: 'Google Gemini', icon: 'zap' },
        { id: 'custom', name: 'Custom Endpoint', icon: 'settings' }
    ];
    
    let activeProvider = config.provider || 'ollama';
    
    wrapper.innerHTML = `
        <div class="flex flex-col md:flex-row gap-6 h-full mt-4">
            <!-- Sidebar -->
            <div class="w-full md:w-1/4 flex flex-col gap-2">
                ${providers.map(p => `
                    <button onclick="selectAIProvider('${p.id}')" 
                            id="btn-provider-${p.id}"
                            class="provider-btn flex items-center gap-3 px-4 py-3 rounded-lg text-left transition-colors ${activeProvider === p.id ? 'bg-blue-600 text-white' : 'bg-gray-700 text-gray-300 hover:bg-gray-600'}">
                        <i data-lucide="${p.icon}" class="w-5 h-5"></i>
                        <span class="font-medium">${p.name}</span>
                    </button>
                `).join('')}
            </div>
            
            <!-- Content Area -->
            <div class="flex-1 bg-gray-900 rounded-lg border border-gray-700 p-6">
                <input type="hidden" id="ai-provider" value="${activeProvider}">
                
                <!-- Dynamic Content Forms -->
                <div id="provider-settings-content"></div>
                
                <!-- Action Bar -->
                <div class="mt-6 pt-6 border-t border-gray-800 flex justify-between items-center">
                    <div id="connection-status" class="text-sm text-gray-400"></div>
                    <div class="flex gap-3">
                        <button onclick="testAIConnection()" class="px-4 py-2 bg-gray-700 hover:bg-gray-600 text-white rounded font-medium transition-colors">Test Connection</button>
                        <button onclick="saveAISettings()" class="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded font-bold transition-colors">Save Changes</button>
                    </div>
                </div>
            </div>
        </div>
    `;
    
    renderProviderForm(activeProvider, config);
    if (typeof lucide !== 'undefined') lucide.createIcons();
}

function renderProviderForm(provider, config) {
    const container = document.getElementById('provider-settings-content');
    if (!container) return;
    
    let html = '';
    
    if (provider === 'ollama') {
        html = `
            <h3 class="text-xl font-bold text-white mb-4">Ollama Configuration</h3>
            <div class="space-y-4">
                <div>
                    <label class="block text-sm text-gray-400 mb-1">Base URL</label>
                    <input type="text" id="ollama-url" value="${config.ollama_base_url || 'http://localhost:11434'}" class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white">
                </div>
                <div>
                    <label class="block text-sm text-gray-400 mb-1">Model Name</label>
                    <div class="flex gap-2">
                        <input type="text" id="ollama-model" value="${config.ollama_model || 'llama3'}" class="flex-1 bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white">
                        <button onclick="scanModels('ollama')" class="bg-purple-600 hover:bg-purple-700 text-white px-3 py-2 rounded"><i data-lucide="refresh-cw" class="w-4 h-4"></i></button>
                    </div>
                </div>
            </div>
        `;
    } else if (provider === 'openrouter') {
        html = `
            <h3 class="text-xl font-bold text-white mb-4">OpenRouter Configuration</h3>
            <div class="space-y-4">
                <div>
                    <label class="block text-sm text-gray-400 mb-1">API Key</label>
                    <input type="password" id="openrouter-key" placeholder="sk-or-..." class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white">
                </div>
                <div>
                    <label class="block text-sm text-gray-400 mb-1">Model</label>
                    <div class="flex gap-2">
                        <input type="text" id="openrouter-model" value="${config.openrouter_model || 'openrouter/claude-3-5-sonnet'}" class="flex-1 bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white">
                        <button onclick="scanModels('openrouter')" class="bg-purple-600 hover:bg-purple-700 text-white px-3 py-2 rounded"><i data-lucide="refresh-cw" class="w-4 h-4"></i></button>
                    </div>
                </div>
            </div>
        `;
    } else if (provider === 'claude') {
        html = `
            <h3 class="text-xl font-bold text-white mb-4">Anthropic Claude</h3>
            <div class="space-y-4">
                <div>
                    <label class="block text-sm text-gray-400 mb-1">API Key</label>
                    <input type="password" id="claude-key" placeholder="sk-ant-..." class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white">
                </div>
                <div>
                    <label class="block text-sm text-gray-400 mb-1">Model</label>
                    <input type="text" id="claude-model" value="${config.claude_model || 'claude-3-opus-20240229'}" class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white">
                </div>
            </div>
        `;
    } else if (provider === 'gemini') {
        html = `
            <h3 class="text-xl font-bold text-white mb-4">Google Gemini</h3>
            <div class="space-y-4">
                <div>
                    <label class="block text-sm text-gray-400 mb-1">API Key</label>
                    <input type="password" id="gemini-key" class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white">
                </div>
                <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                    ${['HARASSMENT', 'HATE_SPEECH', 'SEXUALLY_EXPLICIT', 'DANGEROUS_CONTENT'].map(cat => `
                        <div>
                            <label class="block text-xs text-gray-500 mb-1">${cat}</label>
                            <select class="safety-select w-full bg-gray-900 border border-gray-700 rounded px-2 py-1 text-sm text-white" data-category="HARM_CATEGORY_${cat}">
                                <option value="BLOCK_NONE">BLOCK_NONE</option>
                                <option value="BLOCK_ONLY_HIGH">BLOCK_ONLY_HIGH</option>
                                <option value="BLOCK_MEDIUM_AND_ABOVE">BLOCK_MEDIUM_AND_ABOVE</option>
                            </select>
                        </div>
                    `).join('')}
                </div>
            </div>
        `;
    } else if (provider === 'custom') {
        html = `
            <h3 class="text-xl font-bold text-white mb-4">Custom Endpoint</h3>
            <div class="space-y-4">
                <div>
                    <label class="block text-sm text-gray-400 mb-1">API URL</label>
                    <input type="text" id="custom-url" value="${config.custom_api_url || ''}" placeholder="http://..." class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white">
                </div>
                <div>
                    <label class="block text-sm text-gray-400 mb-1">API Key (Optional)</label>
                    <input type="password" id="custom-key" class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white">
                </div>
                <div>
                    <label class="block text-sm text-gray-400 mb-1">Model Name</label>
                    <input type="text" id="custom-model" value="${config.custom_api_model || ''}" class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white">
                </div>
            </div>
        `;
    }
    
    container.innerHTML = html;
    if (typeof lucide !== 'undefined') lucide.createIcons();
}

window.selectAIProvider = function(provider) {
    document.querySelectorAll('.provider-btn').forEach(btn => {
        btn.classList.remove('bg-blue-600', 'text-white');
        btn.classList.add('bg-gray-700', 'text-gray-300');
    });
    const btn = document.getElementById('btn-provider-' + provider);
    if (btn) {
        btn.classList.remove('bg-gray-700', 'text-gray-300');
        btn.classList.add('bg-blue-600', 'text-white');
    }
    
    document.getElementById('ai-provider').value = provider;
    renderProviderForm(provider, window.currentAIConfig || {});
}

async function testAIConnection() {
    const provider = document.getElementById('ai-provider').value;
    const statusEl = document.getElementById('connection-status');
    statusEl.innerHTML = '<span class="text-yellow-500 animate-pulse">Testing connection...</span>';
    
    let payload = { provider };
    
    // Gather current values from form
    if (provider === 'ollama') payload.base_url = document.getElementById('ollama-url').value;
    if (provider === 'openrouter') payload.api_key = document.getElementById('openrouter-key').value;
    if (provider === 'gemini') payload.api_key = document.getElementById('gemini-key').value;
    if (provider === 'claude') payload.api_key = document.getElementById('claude-key').value;
    if (provider === 'custom') {
        payload.base_url = document.getElementById('custom-url').value;
        payload.api_key = document.getElementById('custom-key').value;
    }

    try {
        const response = await fetch('/api/settings/ai/test', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const data = await response.json();
        
        if (data.success) {
            statusEl.innerHTML = `<span class="text-green-500">✓ ${data.message}</span>`;
        } else {
            statusEl.innerHTML = `<span class="text-red-500">✗ ${data.message}</span>`;
        }
    } catch (e) {
        statusEl.innerHTML = '<span class="text-red-500">Connection error</span>';
    }
}

async function scanModels(provider) {
    const btn = document.querySelector(`button[onclick="scanModels('${provider}')"]`);
    if(btn) btn.innerHTML = '<i data-lucide="loader" class="w-4 h-4 animate-spin"></i>';
    
    let apiKey = '';
    let baseUrl = '';
    
    if (provider === 'openrouter') apiKey = document.getElementById('openrouter-key').value;
    if (provider === 'ollama') baseUrl = document.getElementById('ollama-url').value;

    try {
        const response = await fetch('/api/settings/scan-models', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ provider, api_key: apiKey, base_url: baseUrl })
        });
        const data = await response.json();
        
        if (data.models && data.models.length > 0) {
            // Create a select dropdown to replace the input
            const inputId = provider === 'ollama' ? 'ollama-model' : 'openrouter-model';
            const input = document.getElementById(inputId);
            if (input) {
                const select = document.createElement('select');
                select.id = inputId;
                select.className = input.className;
                data.models.forEach(m => {
                    const opt = document.createElement('option');
                    opt.value = m;
                    opt.innerText = m;
                    if (m === input.value) opt.selected = true;
                    select.appendChild(opt);
                });
                input.parentNode.replaceChild(select, input);
            }
            alert(`Found ${data.models.length} models.`);
        } else {
            alert("No models found.");
        }
    } catch (e) {
        alert("Scan failed.");
    } finally {
        if(btn) btn.innerHTML = '<i data-lucide="refresh-cw" class="w-4 h-4"></i>';
        if (typeof lucide !== 'undefined') lucide.createIcons();
    }
}

async function saveAISettings() {
    const provider = document.getElementById('ai-provider').value;
    
    // Update global config with currently visible form values
    const config = window.currentAIConfig || {};
    config.provider = provider;
    
    if (document.getElementById('claude-key')) config.claude_api_key = document.getElementById('claude-key').value;
    if (document.getElementById('openrouter-key')) config.openrouter_api_key = document.getElementById('openrouter-key').value;
    if (document.getElementById('custom-url')) config.custom_api_url = document.getElementById('custom-url').value;
    if (document.getElementById('custom-key')) config.custom_api_key = document.getElementById('custom-key').value;
    if (document.getElementById('custom-model')) config.custom_api_model = document.getElementById('custom-model').value;
    if (document.getElementById('ollama-model')) config.ollama_model = document.getElementById('ollama-model').value;
    if (document.getElementById('openrouter-model')) config.openrouter_model = document.getElementById('openrouter-model').value;
    if (document.getElementById('ollama-url')) config.ollama_base_url = document.getElementById('ollama-url').value;

    // Gather Safety Settings
    const safetySettings = [];
    document.querySelectorAll('.safety-select').forEach(sel => {
        safetySettings.push({
            category: sel.getAttribute('data-category'),
            threshold: sel.value
        });
    });
    if (safetySettings.length > 0) config.safety_settings = safetySettings;

    try {
        const response = await fetch('/api/settings/ai', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(config)
        });
        const data = await response.json();
        if (data.success) {
            alert("Settings saved!");
            loadDashboardStats(); 
        } else {
            alert("Error: " + (data.error || "Unknown error"));
        }
    } catch (e) { 
        console.error("Save failed:", e);
        alert("Error saving settings"); 
    }
}

async function saveToolSettings() {
    const nmapEnabled = document.getElementById('nmap-enabled').checked;
    try {
        const response = await fetch('/api/settings/tools', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ nmap_enabled: nmapEnabled })
        });
        const data = await response.json();
        if (data.success) alert("Settings saved!");
    } catch (e) { alert("Error saving settings"); }
}

async function loadToolCatalog() {
    try {
        const response = await fetch('/api/tools/cards');
        const cards = await response.json();
        const container = document.getElementById('tool-selector-sidebar');
        if (!container) return;

        container.innerHTML = '';
        
        // Search Bar
        const searchDiv = document.createElement('div');
        searchDiv.className = "mb-4 px-1";
        searchDiv.innerHTML = `
            <input type="text" id="tool-search" placeholder="Search tools..." 
                   class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500"
                   onkeyup="filterTools()">
        `;
        container.appendChild(searchDiv);

        // Add Tool Button
        const addBtn = document.createElement('button');
        addBtn.className = "w-full mb-4 bg-green-600 hover:bg-green-700 text-white py-2 rounded text-sm font-bold flex items-center justify-center";
        addBtn.innerHTML = `<i data-lucide="plus" class="w-4 h-4 mr-2"></i> Add New Tool`;
        addBtn.onclick = openAddToolModal;
        container.appendChild(addBtn);

        // Group by category
        const grouped = {};
        cards.forEach(card => {
            const cat = card.category || 'Misc';
            if (!grouped[cat]) grouped[cat] = [];
            grouped[cat].push(card);
        });

        for (const [category, tools] of Object.entries(grouped)) {
            const catDiv = document.createElement('div');
            catDiv.className = "mb-4 tool-category";
            catDiv.innerHTML = `<h3 class="px-2 text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">${category}</h3>`;
            
            for (const tool of tools) {
                // Check status asynchronously
                const statusRes = await fetch(`/api/tools/${tool.name}/status`);
                const status = await statusRes.json();
                const statusColor = status.installed ? "text-green-500" : "text-red-500";
                const statusIcon = status.installed ? "check-circle" : "x-circle";

                const btn = document.createElement('button');
                btn.className = "tool-item w-full text-left px-2 py-1.5 text-sm rounded hover:bg-gray-700 text-gray-300 hover:text-white transition-colors mb-1 flex items-center justify-between group";
                btn.setAttribute('data-name', tool.name.toLowerCase());
                btn.innerHTML = `
                    <div class="flex items-center">
                        <i data-lucide="terminal" class="w-3 h-3 mr-2 text-gray-500 group-hover:text-white"></i>
                        <span>${tool.name}</span>
                    </div>
                    <i data-lucide="${statusIcon}" class="w-3 h-3 ${statusColor}" title="${status.installed ? 'Installed' : 'Missing'}"></i>
                `;
                btn.onclick = () => loadToolWizard(tool.name);
                catDiv.appendChild(btn);
            }
            container.appendChild(catDiv);
        }
        if (typeof lucide !== 'undefined') lucide.createIcons();
    } catch (e) { console.error("Failed to load catalog", e); }
}

function filterTools() {
    const query = document.getElementById('tool-search').value.toLowerCase();
    document.querySelectorAll('.tool-item').forEach(btn => {
        const name = btn.getAttribute('data-name');
        if (name.includes(query)) btn.classList.remove('hidden');
        else btn.classList.add('hidden');
    });
}

function openAddToolModal() {
    // Create modal if not exists
    let modal = document.getElementById('add-tool-modal');
    if (!modal) {
        modal = document.createElement('div');
        modal.id = 'add-tool-modal';
        modal.className = "fixed inset-0 bg-black bg-opacity-75 flex items-center justify-center z-50";
        modal.innerHTML = `
            <div class="bg-gray-900 rounded-lg border border-gray-700 p-6 w-full max-w-lg">
                <h2 class="text-xl font-bold text-white mb-4">Add Custom Tool</h2>
                <form id="add-tool-form" class="space-y-4">
                    <div>
                        <label class="block text-sm text-gray-400 mb-1">Tool Name</label>
                        <input type="text" name="name" required class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white">
                    </div>
                    <div>
                        <label class="block text-sm text-gray-400 mb-1">Executable Path</label>
                        <input type="text" name="executable" required class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white" placeholder="/usr/bin/tool">
                    </div>
                    <div>
                        <label class="block text-sm text-gray-400 mb-1">Category</label>
                        <input type="text" name="category" class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white" value="Custom">
                    </div>
                    <div>
                        <label class="block text-sm text-gray-400 mb-1">Description</label>
                        <textarea name="description" class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white" rows="2"></textarea>
                    </div>
                    <div>
                        <label class="block text-sm text-gray-400 mb-1">Command Template (Optional)</label>
                        <input type="text" name="command_template" class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white" placeholder="{executable} -u {target}">
                        <p class="text-xs text-gray-500 mt-1">Use {arg_name} placeholders.</p>
                    </div>
                    <div>
                        <label class="block text-sm text-gray-400 mb-1">Arguments (JSON)</label>
                        <textarea name="arguments" class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white font-mono text-xs" rows="4">{"target": {"type": "string", "required": true}}</textarea>
                    </div>
                    <div class="flex justify-end space-x-3 mt-6">
                        <button type="button" onclick="document.getElementById('add-tool-modal').remove()" class="px-4 py-2 text-gray-400 hover:text-white">Cancel</button>
                        <button type="submit" class="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded font-bold">Save Tool</button>
                    </div>
                </form>
            </div>
        `;
        document.body.appendChild(modal);
        
        document.getElementById('add-tool-form').onsubmit = async (e) => {
            e.preventDefault();
            const formData = new FormData(e.target);
            const data = Object.fromEntries(formData.entries());
            
            try {
                data.arguments = JSON.parse(data.arguments);
            } catch (err) {
                alert("Invalid JSON in Arguments field");
                return;
            }

            try {
                const res = await fetch('/api/tools/add', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(data)
                });
                const result = await res.json();
                if (result.status === 'success') {
                    document.getElementById('add-tool-modal').remove();
                    loadToolCatalog();
                } else {
                    alert("Error: " + result.detail);
                }
            } catch (err) {
                console.error(err);
                alert("Failed to add tool");
            }
        };
    }
}

async function loadToolWizard(toolName) {
    const response = await fetch(`/api/tools/${toolName}/schema`);
    const schema = await response.json();
    const panel = document.getElementById('tool-config-panel');
    if (!panel) return;

    let formHtml = `<div class="p-6 bg-gray-900 rounded-lg border border-gray-800">
        <h2 class="text-xl font-bold mb-4 flex items-center"><i data-lucide="settings" class="mr-2"></i> ${toolName}</h2>
        <form id="wizard-form" class="space-y-4">`;
    
    for (const [key, prop] of Object.entries(schema.properties)) {
        const isRequired = schema.required && schema.required.includes(key);
        formHtml += `<div>
            <label class="block text-sm font-medium text-gray-400 mb-1">${prop.description || key}${isRequired ? ' *' : ''}</label>`;
        
        if (prop.enum) {
            formHtml += `<select name="${key}" class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white focus:ring-2 focus:ring-blue-500 outline-none">
                ${prop.enum.map(opt => `<option value="${opt}">${opt}</option>`).join('')}
            </select>`;
        } else if (prop.type === 'boolean') {
            formHtml += `<input type="checkbox" name="${key}" class="h-4 w-4 rounded border-gray-700 bg-gray-800 text-blue-600 focus:ring-offset-gray-900">`;
        } else {
            formHtml += `<input type="text" name="${key}" placeholder="${prop.default || ''}" class="w-full bg-gray-800 border border-gray-700 rounded px-3 py-2 text-white focus:ring-2 focus:ring-blue-500 outline-none">`;
        }
        formHtml += `</div>`;
    }

    formHtml += `<div class="pt-6 border-t border-gray-800 mt-6 flex flex-col space-y-4">
        <div class="p-3 bg-black rounded text-xs font-mono text-green-400 border border-gray-800" id="cmd-preview">
            Command Preview: <span class="text-gray-500">${toolName} ...</span>
        </div>
        <button type="submit" class="w-full bg-blue-600 hover:bg-blue-700 text-white py-3 rounded font-bold transition-colors">Execute Tool</button>
    </div></form></div>`;
    
    panel.innerHTML = formHtml;
    if (typeof lucide !== 'undefined') lucide.createIcons();

    // Bind submission
    const form = document.getElementById('wizard-form');
    form.onsubmit = async (e) => {
        e.preventDefault();
        const formData = new FormData(e.target);
        const args = Object.fromEntries(formData.entries());
        
        const btn = form.querySelector('button[type="submit"]');
        btn.disabled = true;
        btn.innerText = "Launching...";

        try {
            const response = await fetch('/api/tools/execute', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name: toolName, args: args })
            });
            const data = await response.json();
            
            if (data.mission_id) {
                switchTab('terminal');
                addTerminalLine("System", `Started ${toolName} (Mission ${data.mission_id})`, "success");
                if (typeof setupMissionWebSocket === 'function') {
                    setupMissionWebSocket(data.mission_id);
                }
            } else {
                alert("Failed to start tool.");
            }
        } catch (err) {
            console.error(err);
            alert("Error executing tool.");
        } finally {
            btn.disabled = false;
            btn.innerText = "Execute Tool";
        }
    };
}

async function viewScanOutput(scanId) {
    try {
        const response = await fetch(`/api/reports/${scanId}`);
        if (!response.ok) throw new Error("Report not found");
        const report = await response.json();
        
        const modalId = 'report-modal-' + scanId;
        if (document.getElementById(modalId)) document.getElementById(modalId).remove();
        
        const modal = document.createElement('div');
        modal.id = modalId;
        modal.className = "fixed inset-0 bg-black bg-opacity-90 flex items-center justify-center z-50 p-4 backdrop-blur-sm";
        
        // Generate Findings HTML
        let findingsHtml = report.vulnerabilities.length === 0 
            ? '<div class="text-center py-10 text-gray-500"><i data-lucide="check-circle" class="w-12 h-12 mx-auto mb-2 opacity-50"></i><p>No vulnerabilities detected.</p></div>' 
            : report.vulnerabilities.map(v => {
                const color = v.severity === 'CRITICAL' ? 'text-red-500 border-red-500' : 
                              v.severity === 'HIGH' ? 'text-orange-500 border-orange-500' : 
                              v.severity === 'MEDIUM' ? 'text-yellow-500 border-yellow-500' :
                              'text-blue-400 border-blue-400';
                return `
                <div class="bg-gray-900 p-4 rounded border-l-4 ${color.split(' ')[1]} mb-3 hover:bg-gray-800 transition-colors">
                    <div class="flex justify-between items-start mb-2">
                        <h4 class="font-bold text-white text-lg">${v.title}</h4>
                        <span class="text-xs font-bold ${color.split(' ')[0]} bg-gray-950 px-2 py-1 rounded border border-current">${v.severity}</span>
                    </div>
                    <p class="text-sm text-gray-300 mb-2">${v.description}</p>
                    <div class="flex gap-4 text-xs text-gray-500 font-mono bg-black p-2 rounded">
                        <span>LOC: ${v.location}</span>
                        <span>TOOL: ${v.tool || 'Unknown'}</span>
                    </div>
                </div>`;
            }).join('');

        // Generate Logs HTML
        const logsHtml = `
            <div class="bg-black p-4 rounded font-mono text-xs text-gray-300 h-[500px] overflow-y-auto border border-gray-800">
                ${report.logs.map(l => {
                    let color = "text-gray-400";
                    if (l.level === "ERROR") color = "text-red-500";
                    if (l.level === "SUCCESS") color = "text-green-500";
                    if (l.level === "WARNING") color = "text-yellow-500";
                    return `<div class="mb-1"><span class="text-gray-600">[${l.time}]</span> <span class="${color} font-bold">[${l.level}]</span> ${l.message}</div>`;
                }).join('')}
            </div>`;

        modal.innerHTML = `
            <div class="bg-gray-800 rounded-xl border border-gray-700 w-full max-w-5xl h-[85vh] flex flex-col shadow-2xl overflow-hidden">
                <!-- Header -->
                <div class="p-5 border-b border-gray-700 flex justify-between items-center bg-gray-900">
                    <div>
                        <h2 class="text-2xl font-bold text-white flex items-center gap-3">
                            ${report.target}
                            <span class="text-xs font-normal bg-gray-800 text-gray-400 px-2 py-1 rounded border border-gray-700">${report.id}</span>
                        </h2>
                        <p class="text-sm text-gray-400 mt-1">Scan Status: <span class="${report.scan_duration === 'In Progress' ? 'text-blue-400' : 'text-green-400'}">${report.scan_duration}</span></p>
                    </div>
                    <div class="flex gap-3">
                        <a href="/api/reports/${scanId}/export?format=html" target="_blank" class="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded font-bold text-sm flex items-center gap-2">
                            <i data-lucide="file-text" class="w-4 h-4"></i> Report
                        </a>
                        <button onclick="document.getElementById('${modalId}').remove()" class="text-gray-400 hover:text-white p-2 hover:bg-gray-800 rounded">
                            <i data-lucide="x" class="w-6 h-6"></i>
                        </button>
                    </div>
                </div>
                
                <!-- Tabs -->
                <div class="flex border-b border-gray-700 bg-gray-800/50">
                    <button class="px-6 py-3 text-sm font-medium text-white border-b-2 border-blue-500 bg-gray-800" onclick="switchModalTab(this, 'tab-findings')">Findings (${report.vulnerabilities.length})</button>
                    <button class="px-6 py-3 text-sm font-medium text-gray-400 hover:text-white border-b-2 border-transparent" onclick="switchModalTab(this, 'tab-logs')">Raw Logs</button>
                </div>
                
                <!-- Content -->
                <div class="p-6 overflow-y-auto flex-1 bg-gray-900/50">
                    <div id="tab-findings" class="modal-tab-content">
                        ${findingsHtml}
                    </div>
                    <div id="tab-logs" class="modal-tab-content hidden">
                        ${logsHtml}
                    </div>
                </div>
            </div>
        `;
        
        document.body.appendChild(modal);
        if (typeof lucide !== 'undefined') lucide.createIcons();
        
    } catch (e) {
        console.error(e);
        alert("Failed to load report details.");
    }
}

// Helper for modal tabs
window.switchModalTab = function(btn, tabId) {
    const modal = btn.closest('.bg-gray-800'); // Find parent modal container
    
    // Update buttons
    modal.querySelectorAll('button[onclick^="switchModalTab"]').forEach(b => {
        b.classList.remove('border-blue-500', 'text-white', 'bg-gray-800');
        b.classList.add('border-transparent', 'text-gray-400');
    });
    btn.classList.remove('border-transparent', 'text-gray-400');
    btn.classList.add('border-blue-500', 'text-white', 'bg-gray-800');
    
    // Update content
    modal.querySelectorAll('.modal-tab-content').forEach(c => c.classList.add('hidden'));
    modal.querySelector('#' + tabId).classList.remove('hidden');
}
