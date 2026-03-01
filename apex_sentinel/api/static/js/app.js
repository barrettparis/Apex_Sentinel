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

// Add this function to render the Safety Settings UI
function renderSafetySettingsUI() {
    if (document.getElementById('safety-settings-section')) return;

    const safetyDiv = document.createElement('div');
    safetyDiv.id = 'safety-settings-section';
    safetyDiv.className = 'mt-6 p-4 bg-gray-800 rounded border border-gray-700 hidden';
    safetyDiv.innerHTML = `
        <h3 class="text-lg font-bold text-white mb-4">Safety Settings (Gemini)</h3>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4" id="safety-grid">
            ${['HARASSMENT', 'HATE_SPEECH', 'SEXUALLY_EXPLICIT', 'DANGEROUS_CONTENT'].map(cat => `
                <div>
                    <label class="block text-sm text-gray-400 mb-1">${cat}</label>
                    <select class="safety-select w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white" data-category="HARM_CATEGORY_${cat}">
                        <option value="BLOCK_NONE">BLOCK_NONE</option>
                        <option value="BLOCK_ONLY_HIGH">BLOCK_ONLY_HIGH</option>
                        <option value="BLOCK_MEDIUM_AND_ABOVE">BLOCK_MEDIUM_AND_ABOVE</option>
                        <option value="BLOCK_LOW_AND_ABOVE">BLOCK_LOW_AND_ABOVE</option>
                    </select>
                </div>
            `).join('')}
        </div>
    `;
    
    // Insert before the save button
    const saveBtn = document.querySelector('button[onclick="saveAISettings()"]');
    if (saveBtn && saveBtn.parentNode) {
        saveBtn.parentNode.insertBefore(safetyDiv, saveBtn);
    }
}

// Add this function to render the Scan Models button
function renderScanButton() {
    if (document.getElementById('btn-scan-models')) return;
    
    const btn = document.createElement('button');
    btn.id = 'btn-scan-models';
    btn.className = 'mt-2 mb-4 bg-purple-600 hover:bg-purple-700 text-white px-4 py-2 rounded text-sm font-bold';
    btn.innerText = 'Scan for Models';
    btn.onclick = scanModels;
    
    // Insert after provider select
    const providerSelect = document.getElementById('ai-provider');
    if (providerSelect && providerSelect.parentNode) {
        providerSelect.parentNode.appendChild(btn);
    }
}

// Add the scan logic
async function scanModels() {
    const provider = document.getElementById('ai-provider').value;
    let apiKey = '';
    let baseUrl = '';
    
    if (provider === 'openrouter') apiKey = document.getElementById('openrouter-key').value;
    if (provider === 'gemini') apiKey = document.getElementById('gemini-key') ? document.getElementById('gemini-key').value : '';
    if (provider === 'ollama') baseUrl = document.getElementById('ollama-url') ? document.getElementById('ollama-url').value : 'http://localhost:11434';

    const btn = document.getElementById('btn-scan-models');
    if(btn) btn.innerText = "Scanning...";

    try {
        const response = await fetch('/api/settings/scan-models', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ provider, api_key: apiKey, base_url: baseUrl })
        });
        const data = await response.json();
        
        if (data.models && data.models.length > 0) {
            let selectId = provider + '-model';
            // Handle custom/gemini IDs if they differ
            if (provider === 'gemini') selectId = 'gemini-model'; 
            
            let select = document.getElementById(selectId);
            if (select) {
                select.innerHTML = '';
                data.models.forEach(m => {
                    const opt = document.createElement('option');
                    opt.value = m;
                    opt.innerText = m;
                    select.appendChild(opt);
                });
                alert(`Found ${data.models.length} models.`);
            } else {
                alert(`Models found: ${data.models.join(', ')} (No select element found for ${provider})`);
            }
        } else {
            alert("No models found.");
        }
    } catch (e) {
        console.error(e);
        alert("Scan failed.");
    } finally {
        if(btn) btn.innerText = "Scan Models";
    }
}

async function loadAISettings() {
    renderSafetySettingsUI();
    renderScanButton();
    
    try {
        const response = await fetch('/api/settings');
        if (!response.ok) return;
        const data = await response.json();
        const ai = data.ai || data; // Handle structure variance
        
        // Set provider dropdown
        const providerSelect = document.getElementById('ai-provider');
        if (providerSelect) {
            providerSelect.value = ai.provider || '';
            toggleProviderFields(ai.provider);
        }
        
        // Set values (never pre-fill API keys for security)
        document.getElementById('claude-key').value = '';
        document.getElementById('openrouter-key').value = '';
        document.getElementById('custom-key').value = '';
        document.getElementById('custom-url').value = ai.custom_api_url || '';
        document.getElementById('custom-model').value = ai.custom_api_model || 'gpt-4-turbo';
        document.getElementById('ollama-model').value = ai.ollama_model || 'llama3';
        document.getElementById('openrouter-model').value = ai.openrouter_model || 'openrouter/claude-3-5-sonnet';
        
        // Load Safety Settings
        if (ai.safety_settings) {
            ai.safety_settings.forEach(setting => {
                const sel = document.querySelector(`.safety-select[data-category="${setting.category}"]`);
                if (sel) sel.value = setting.threshold;
            });
        }
        
        // Show detection status
        const detectionStatus = document.getElementById('detection-status');
        if (detectionStatus) {
            if (ai.provider) {
                if (ai.provider === 'ollama') {
                    detectionStatus.innerHTML = '<span class="text-green-500">✓ Ollama auto-detected on ' + ai.ollama_base_url + '</span>';
                } else {
                    detectionStatus.innerHTML = '<span class="text-blue-500">Using provider: ' + ai.provider + '</span>';
                }
            } else {
                // Try to detect Ollama immediately
                try {
                    const ollamaResp = await fetch('http://localhost:11434/api/tags', { 
                        method: 'GET',
                        signal: AbortSignal.timeout(2000)
                    });
                    if (ollamaResp.ok) {
                        detectionStatus.innerHTML = '<span class="text-green-500">✓ Ollama detected locally. Select "Ollama" to enable auto-detection.</span>';
                    } else {
                        detectionStatus.innerHTML = '<span class="text-yellow-500">No provider configured. Select one above.</span>';
                    }
                } catch (e) {
                    detectionStatus.innerHTML = '<span class="text-yellow-500">No provider configured. Select one above.</span>';
                }
            }
        }
        
    } catch (e) { 
        console.error('Failed to load AI settings:', e); 
    }
}

function toggleProviderFields(provider) {
    // Hide all provider-specific sections first
    const sections = ['claude-section', 'openrouter-section', 'custom-section', 'ollama-section', 'gemini-section'];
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

    // Show safety settings only for Gemini
    const safetySec = document.getElementById('safety-settings-section');
    if (safetySec) {
        if (provider === 'gemini') safetySec.classList.remove('hidden');
        else safetySec.classList.add('hidden');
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
    
    // Gather Safety Settings
    const safetySettings = [];
    document.querySelectorAll('.safety-select').forEach(sel => {
        safetySettings.push({
            category: sel.getAttribute('data-category'),
            threshold: sel.value
        });
    });

    try {
        const response = await fetch('/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                ai_provider: provider,
                claude_api_key: claudeKey,
                openrouter_api_key: openrouterKey,
                custom_api_url: customUrl,
                custom_api_key: customKey,
                custom_api_model: customModel,
                ollama_model: ollamaModel,
                openrouter_model: openrouterModel,
                safety_settings: safetySettings
            })
        });
        const data = await response.json();
        if (data.status === "updated") {
            alert("Settings saved!");
            loadDashboardStats(); // Refresh dashboard status immediately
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

// Helper to view scan output (simple alert for now or log to terminal)
async function viewScanOutput(scanId) {
    try {
        const response = await fetch(`/api/reports/${scanId}`);
        if (!response.ok) throw new Error("Report not found");
        const report = await response.json();
        
        // Create Modal
        const modalId = 'report-modal-' + scanId;
        let modal = document.getElementById(modalId);
        if (modal) modal.remove();
        
        modal = document.createElement('div');
        modal.id = modalId;
        modal.className = "fixed inset-0 bg-black bg-opacity-80 flex items-center justify-center z-50 p-4";
        
        let findingsHtml = report.vulnerabilities.length === 0 
            ? '<p class="text-gray-400 italic">No vulnerabilities found.</p>' 
            : report.vulnerabilities.map(v => {
                const color = v.severity === 'CRITICAL' ? 'text-red-500 border-red-500' : 
                              v.severity === 'HIGH' ? 'text-orange-500 border-orange-500' : 
                              'text-blue-400 border-blue-400';
                return `
                <div class="bg-gray-900 p-3 rounded border-l-4 ${color.split(' ')[1]} mb-2">
                    <div class="flex justify-between">
                        <h4 class="font-bold text-white">${v.title}</h4>
                        <span class="text-xs font-bold ${color.split(' ')[0]} border border-current px-1 rounded">${v.severity}</span>
                    </div>
                    <p class="text-sm text-gray-400 mt-1">${v.description}</p>
                    <div class="text-xs text-gray-500 mt-1 font-mono">${v.location}</div>
                </div>`;
            }).join('');

        modal.innerHTML = `
            <div class="bg-gray-800 rounded-lg border border-gray-700 w-full max-w-4xl max-h-[90vh] flex flex-col shadow-2xl">
                <div class="p-4 border-b border-gray-700 flex justify-between items-center bg-gray-900 rounded-t-lg">
                    <div>
                        <h2 class="text-xl font-bold text-white">Scan Report: ${report.target}</h2>
                        <p class="text-xs text-gray-400">ID: ${report.id} | Status: ${report.scan_duration}</p>
                    </div>
                    <button onclick="document.getElementById('${modalId}').remove()" class="text-gray-400 hover:text-white">
                        <i data-lucide="x" class="w-6 h-6"></i>
                    </button>
                </div>
                
                <div class="p-6 overflow-y-auto flex-1">
                    <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
                        <div>
                            <h3 class="text-lg font-semibold text-white mb-3 flex items-center"><i data-lucide="shield-alert" class="mr-2"></i> Findings</h3>
                            ${findingsHtml}
                        </div>
                        <div>
                            <h3 class="text-lg font-semibold text-white mb-3 flex items-center"><i data-lucide="file-text" class="mr-2"></i> Actions</h3>
                            <div class="space-y-2">
                                <a href="/api/reports/${scanId}/export?format=html" target="_blank" class="block w-full text-center bg-blue-600 hover:bg-blue-700 text-white py-2 rounded font-bold">
                                    Download HTML Report
                                </a>
                                <a href="/api/reports/${scanId}/export?format=json" target="_blank" class="block w-full text-center bg-gray-700 hover:bg-gray-600 text-white py-2 rounded">
                                    Export JSON
                                </a>
                                <a href="/api/missions/${scanId}/logs/download" target="_blank" class="block w-full text-center bg-gray-700 hover:bg-gray-600 text-white py-2 rounded">
                                    Download Raw Logs
                                </a>
                            </div>
                            
                            <h3 class="text-lg font-semibold text-white mb-3 mt-6 flex items-center"><i data-lucide="terminal" class="mr-2"></i> Recent Logs</h3>
                            <div class="bg-black p-3 rounded font-mono text-xs text-gray-300 h-64 overflow-y-auto border border-gray-700">
                                ${report.logs.slice(-50).map(l => `<div><span class="text-gray-500">[${l.time}]</span> ${l.message}</div>`).join('')}
                            </div>
                        </div>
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
