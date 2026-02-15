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
    const endpoint = isAuto ? '/api/scan/ai' : '/api/scan/nmap';

    const btnStart = document.getElementById('btn-start-scan');
    if (btnStart) {
        btnStart.disabled = true;
        btnStart.innerText = "Starting...";
    }

    try {
        const response = await fetch(endpoint, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ target: target })
        });
        
        const data = await response.json();
        
        if (data.success || data.status === 'started') {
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
            addTerminalLine("System", `Scan initiated against ${target} (${isAuto ? 'AI Mode' : 'Nmap Mode'})`, "success");
            
            if (data.output) {
                // Nmap output
                addTerminalLine("Nmap", "Scan completed successfully.", "success");
                addTerminalLine("Output", data.output, "output");
            } else if (data.message) {
                // AI Async message
                addTerminalLine("System", data.message, "info");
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
            const response = await fetch('/api/terminal', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ command: cmd })
            });
            
            const data = await response.json();
            
            if (data.ai_command) {
                addTerminalLine("AI", `Executing: ${data.ai_command}`, "ai-cmd");
            }
            
            if (data.stdout) addTerminalLine("Output", data.stdout, "output");
            if (data.stderr) addTerminalLine("Error", data.stderr, "error");
            if (data.error) addTerminalLine("System", data.error, "error");
            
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
        const response = await fetch('/api/system/stats');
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
        reports.forEach(r => {
            const item = document.createElement('div');
            item.className = 'bg-gray-800 p-4 rounded border border-gray-700 mb-4 flex justify-between items-center';
            item.innerHTML = `
                <div>
                    <h3 class="font-bold text-white">${r.title}</h3>
                    <p class="text-xs text-gray-500">${new Date(r.timestamp).toLocaleString()}</p>
                </div>
                <button class="bg-gray-700 hover:bg-gray-600 px-3 py-1 rounded text-sm">Download</button>
            `;
            list.appendChild(item);
        });
    } catch (e) { console.error(e); }
}

// Settings
async function loadAISettings() {
    try {
        const response = await fetch('/api/settings');
        if (!response.ok) return;
        const data = await response.json();
        const ai = data.ai;
        
        // Set provider dropdown
        const providerSelect = document.getElementById('ai-provider');
        if (providerSelect) {
            providerSelect.value = ai.provider || '';
            // Toggle visibility of provider-specific fields
            toggleProviderFields(ai.provider);
        }
        
        // Set values (never pre-fill API keys for security)
        const claudeKeyField = document.getElementById('claude-key');
        if (claudeKeyField) claudeKeyField.value = '';
        
        const openrouterKeyField = document.getElementById('openrouter-key');
        if (openrouterKeyField) openrouterKeyField.value = '';
        
        const customUrlField = document.getElementById('custom-url');
        if (customUrlField) customUrlField.value = ai.custom_api_url || '';
        
        const customKeyField = document.getElementById('custom-key');
        if (customKeyField) customKeyField.value = '';
        
        const customModelField = document.getElementById('custom-model');
        if (customModelField) customModelField.value = ai.custom_api_model || 'gpt-4-turbo';
        
        const ollamaModelField = document.getElementById('ollama-model');
        if (ollamaModelField) ollamaModelField.value = ai.ollama_model || 'llama3';
        
        const openrouterModelField = document.getElementById('openrouter-model');
        if (openrouterModelField) openrouterModelField.value = ai.openrouter_model || 'openrouter/claude-3-5-sonnet';
        
        // Show detection status
        const detectionStatus = document.getElementById('detection-status');
        if (detectionStatus) {
            if (ai.provider === 'ollama') {
                detectionStatus.innerHTML = '<span class="text-green-500">✓ Ollama auto-detected on ' + ai.ollama_base_url + '</span>';
            } else if (ai.provider) {
                detectionStatus.innerHTML = '<span class="text-blue-500">Using provider: ' + ai.provider + '</span>';
            } else {
                // Check if Ollama is reachable if no provider set
                try {
                    const ollamaResp = await fetch('http://localhost:11434/api/tags', { 
                        method: 'GET',
                        headers: { 'Content-Type': 'application/json' },
                        signal: AbortSignal.timeout(2000)
                    });
                    if (ollamaResp.ok) {
                        detectionStatus.innerHTML = '<span class="text-green-500">✓ Ollama detected locally. Select "Ollama" to enable.</span>';
                    } else {
                        detectionStatus.innerHTML = '<span class="text-yellow-500">No provider configured or detected.</span>';
                    }
                } catch (e) {
                    detectionStatus.innerHTML = '<span class="text-yellow-500">No provider configured or detected.</span>';
                }
            }
        }
        
    } catch (e) { 
        console.error('Failed to load AI settings:', e); 
    }
}

function toggleProviderFields(provider) {
    // Hide all provider-specific sections first
    const sections = ['claude-section', 'openrouter-section', 'custom-section', 'ollama-section'];
    sections.forEach(id => {
        const el = document.getElementById(id);
        if (el) el.classList.add('hidden');
    });
    
    // Show selected provider's section
    if (provider === 'claude') {
        document.getElementById('claude-section').classList.remove('hidden');
    } else if (provider === 'openrouter') {
        document.getElementById('openrouter-section').classList.remove('hidden');
    } else if (provider === 'custom') {
        document.getElementById('custom-section').classList.remove('hidden');
    } else if (provider === 'ollama') {
        document.getElementById('ollama-section').classList.remove('hidden');
    }
}

async function saveAISettings() {
    const provider = document.getElementById('ai-provider').value;
    const claudeKey = document.getElementById('claude-key').value;
    const openrouterKey = document.getElementById('openrouter-key').value;
    const customUrl = document.getElementById('custom-url').value;
    const customKey = document.getElementById('custom-key').value;
    const customModel = document.getElementById('custom-model').value;
    const ollamaModel = document.getElementById('ollama-model').value;
    const openrouterModel = document.getElementById('openrouter-model').value;
    
    try {
        const response = await fetch('/api/settings/ai', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                provider: provider,
                claude_api_key: claudeKey,
                openrouter_api_key: openrouterKey,
                custom_api_url: customUrl,
                custom_api_key: customKey,
                custom_api_model: customModel,
                ollama_model: ollamaModel,
                openrouter_model: openrouterModel
            })
        });
        const data = await response.json();
        if (data.success) {
            alert("Settings saved!");
            loadAISettings(); // Refresh to show detection status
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

// Helper to view scan output (simple alert for now or log to terminal)
function viewScanOutput(scanId) {
    // In a real app, fetch specific scan details. 
    // Here we just switch to terminal and say "Check logs"
    switchTab('terminal');
    addTerminalLine("System", "To view past scan details, check the server logs or database.", "info");
}
