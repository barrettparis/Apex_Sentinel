// State
let currentCwd = '/app';
const input = document.getElementById('cmd-input');
const output = document.getElementById('terminal-output');
const historyDiv = document.getElementById('history');
const promptCwd = document.getElementById('prompt-cwd');
let isSaving = false;

// Initialization
document.addEventListener('DOMContentLoaded', () => {
    loadSettings();
    loadDashboardData();
    setupAutosave();
    startLiveUpdates();
    
    // Bind Scan Button
    const scanBtn = document.getElementById('btn-start-scan');
    if (scanBtn) scanBtn.addEventListener('click', runScan);

    // Bind Report Button
    const reportBtn = document.getElementById('btn-generate-report');
    if (reportBtn) reportBtn.addEventListener('click', generateReport);
    
    // Focus terminal input if on terminal tab
    if (!document.getElementById('terminal-tab').classList.contains('hidden')) {
        input.focus();
    }
});

// Tab Switching Logic
function switchTab(tabName) {
    // Hide all tabs
    document.querySelectorAll('.tab-content').forEach(el => el.classList.add('hidden'));
    
    // Show selected tab
    const selectedTab = document.getElementById(tabName + '-tab');
    if (selectedTab) {
        selectedTab.classList.remove('hidden');
    }

    // Update Sidebar Active State
    document.querySelectorAll('.nav-btn').forEach(btn => {
        btn.classList.remove('active-nav');
        if (btn.getAttribute('onclick').includes(tabName)) {
            btn.classList.add('active-nav');
        }
    });

    // Load data based on tab
    if (tabName === 'dashboard') loadDashboardData();
    if (tabName === 'scan-results') loadScanResults();
    if (tabName === 'vulnerabilities') loadVulnerabilities();
    if (tabName === 'reports') loadReports();

    // Special handling for terminal
    if (tabName === 'terminal') {
        setTimeout(() => {
            input.focus();
            output.scrollTop = output.scrollHeight;
        }, 50);
    }
}

// Terminal Logic
input.addEventListener('keydown', async function(e) {
    if (e.key === 'Enter') {
        const cmd = this.value;
        if (!cmd.trim()) return;
        
        // INTERCEPT CLEAR COMMAND
        if (cmd.trim() === 'clear') {
            clearTerminal();
            this.value = '';
            return;
        }
        
        // Add command to history
        addToHistory(cmd, true);
        this.value = '';
        
        // Scroll to bottom
        output.scrollTop = output.scrollHeight;

        try {
            const response = await axios.post('/api/terminal', { command: cmd });
            const result = response.data;
            
            // Display AI Translation if present
            if (result.ai_command) {
                const aiMsg = document.createElement('div');
                aiMsg.className = 'text-purple-400 font-mono text-sm opacity-80 mb-1';
                aiMsg.innerHTML = `🤖 Generated: <span class="text-yellow-300">${result.ai_command}</span>`;
                historyDiv.appendChild(aiMsg);
            }
            
            if (result.stdout) addToHistory(result.stdout, false, 'text-gray-300');
            if (result.stderr) addToHistory(result.stderr, false, 'text-red-400');
            if (result.error) addToHistory(result.error, false, 'text-red-500 font-bold');
            
            // Update CWD
            if (result.cwd) {
                currentCwd = result.cwd;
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

// Settings Logic
async function loadSettings() {
    try {
        const response = await axios.get('/api/settings');
        const data = response.data;
        
        // Update Status Cards
        const aiStatus = document.getElementById('ai-status');
        if (aiStatus) aiStatus.textContent = data.ai.claude_configured ? '✅' : '❌';
        
        const nmapStatus = document.getElementById('nmap-status');
        if (nmapStatus) nmapStatus.textContent = data.tools.nmap_available ? '✅' : '❌';
        
        // Update Tools Count
        const toolsResponse = await axios.get('/api/tools');
        const toolsCount = document.getElementById('tools-count');
        if (toolsCount) toolsCount.textContent = Object.keys(toolsResponse.data.available).length;

        // Update Settings Inputs
        const nmapCheckbox = document.getElementById('nmap-enabled');
        if (nmapCheckbox) nmapCheckbox.checked = data.tools.nmap_enabled;

    } catch (error) {
        console.error('Error loading settings:', error);
    }
}

async function saveAISettings(silent = false) {
    if (isSaving) return;

    const key = document.getElementById('claude-key').value;
    if (!key) { 
        if (!silent) alert('Enter API key'); 
        return; 
    }

    isSaving = true;

    try {
        await axios.post('/api/settings/ai', { claude_api_key: key });
        if (!silent) alert('Settings Saved!');
        else showSaveToast('AI Settings Saved');
        
        loadSettings();
        document.getElementById('claude-key').value = ''; // Clear for security
    } catch (error) { 
        if (!silent) alert('Error: ' + error.message); 
    } finally {
        isSaving = false;
    }
}

async function saveToolSettings(silent = false) {
    if (isSaving) return; // Add lock
    isSaving = true;

    try {
        await axios.post('/api/settings/tools', {
            nmap_enabled: document.getElementById('nmap-enabled').checked
        });
        if (!silent) alert('Settings Saved!');
        else showSaveToast('Tool Settings Saved');
        
        loadSettings();
    } catch (error) { 
        if (!silent) alert('Error: ' + error.message); 
        // Revert checkbox on error if needed
        loadSettings();
    } finally {
        isSaving = false;
    }
}

function setupAutosave() {
    // Autosave Nmap toggle on change
    const nmapCheckbox = document.getElementById('nmap-enabled');
    if (nmapCheckbox) {
        nmapCheckbox.addEventListener('change', () => saveToolSettings(true));
    }

    // Autosave API Key on blur (focus lost)
    const claudeKey = document.getElementById('claude-key');
    if (claudeKey) {
        claudeKey.addEventListener('blur', () => {
            if (claudeKey.value.trim()) saveAISettings(true);
        });
    }
}

function showSaveToast(message) {
    const toast = document.createElement('div');
    toast.className = 'fixed bottom-5 right-5 bg-green-600 text-white px-4 py-2 rounded shadow-lg transition-opacity duration-500 z-50';
    toast.textContent = message;
    document.body.appendChild(toast);
    
    // Fade out and remove
    setTimeout(() => {
        toast.style.opacity = '0';
        setTimeout(() => toast.remove(), 500);
    }, 2000);
}

// System Stats Polling
setInterval(updateSystemStats, 2000);

async function updateSystemStats() {
    // Only update if dashboard is visible to save resources
    if (document.getElementById('dashboard-tab').classList.contains('hidden')) return;

    try {
        const response = await axios.get('/api/system/stats');
        const data = response.data;
        
        // Update CPU
        const cpuBar = document.getElementById('cpu-bar');
        const cpuText = document.getElementById('cpu-text');
        if (cpuBar && cpuText) {
            cpuBar.style.width = `${data.cpu}%`;
            cpuText.textContent = `${data.cpu}%`;
            
            // Dynamic Color
            const cpuColor = data.cpu > 80 ? 'bg-red-500' : (data.cpu > 50 ? 'bg-yellow-500' : 'bg-green-500');
            cpuBar.className = `h-2 rounded-full transition-all duration-500 ${cpuColor}`;
            cpuText.className = `font-mono ${data.cpu > 80 ? 'text-red-500' : 'text-green-500'}`;
        }

        // Update Memory
        const memBar = document.getElementById('mem-bar');
        const memText = document.getElementById('mem-text');
        if (memBar && memText) {
            memBar.style.width = `${data.memory}%`;
            memText.textContent = `${data.memory}%`;
            
            const memColor = data.memory > 80 ? 'bg-red-500' : 'bg-blue-500';
            memBar.className = `h-2 rounded-full transition-all duration-500 ${memColor}`;
        }
    } catch (e) {
        console.error("Stats error", e);
    }
}

function clearTerminal() {
    historyDiv.innerHTML = '';
    input.focus();
}

// ====================================================================
// NEW DATA LOADING FUNCTIONS
// ====================================================================

function startLiveUpdates() {
    // Poll for data updates every 3 seconds
    setInterval(() => {
        // Don't refresh if we are currently saving settings or typing
        if (isSaving) return;
        
        // Determine active tab
        const activeTab = document.querySelector('.tab-content:not(.hidden)');
        if (!activeTab) return;
        const tabId = activeTab.id;

        // Refresh data based on active view
        if (tabId === 'dashboard-tab') loadDashboardData();
        else if (tabId === 'scan-results-tab') loadScanResults();
        else if (tabId === 'vulnerabilities-tab') loadVulnerabilities();
        else if (tabId === 'reports-tab') loadReports();
        
    }, 3000);
}

async function loadDashboardData() {
    try {
        const response = await axios.get('/api/dashboard/summary');
        const data = response.data;
        
        // Update Counts (using defensive checks for IDs)
        const scanCountEl = document.getElementById('total-scans-count');
        if (scanCountEl) scanCountEl.textContent = data.stats.total_scans;
        
        const vulnCountEl = document.getElementById('vuln-count');
        if (vulnCountEl) vulnCountEl.textContent = data.stats.total_vulns;
        
        const highSevEl = document.getElementById('high-severity-count');
        if (highSevEl) highSevEl.textContent = data.stats.high_severity;

        // Update Recent Activity List
        const activityList = document.getElementById('recent-activity-list');
        if (activityList) {
            activityList.innerHTML = '';
            if (data.recent_activity.length === 0) {
                activityList.innerHTML = '<div class="text-gray-500 text-sm italic p-2">No recent activity</div>';
            } else {
                data.recent_activity.forEach(item => {
                    const div = document.createElement('div');
                    div.className = 'flex justify-between items-center py-2 border-b border-gray-700 last:border-0';
                    div.innerHTML = `
                        <div>
                            <div class="text-sm text-white font-medium">${item.title}</div>
                            <div class="text-xs text-gray-500">${item.timestamp.split('T')[0]}</div>
                        </div>
                        <span class="text-xs px-2 py-1 rounded font-bold ${item.type === 'scan' ? 'bg-blue-900 text-blue-200' : 'bg-purple-900 text-purple-200'}">
                            ${item.type.toUpperCase()}
                        </span>
                    `;
                    activityList.appendChild(div);
                });
            }
        }
    } catch (e) {
        console.error("Failed to load dashboard data", e);
    }
}

async function runScan() {
    const targetInput = document.getElementById('scan-target');
    const target = targetInput ? targetInput.value : '';
    
    // Check for Autonomous Mode
    const autoMode = document.getElementById('auto-mode-checkbox');
    const isAuto = autoMode ? autoMode.checked : false;
    
    if (!target) { alert('Please enter a target IP/Domain'); return; }
    
    const btn = document.getElementById('btn-start-scan');
    const originalText = btn.textContent;
    btn.textContent = isAuto ? 'Initializing Mission...' : 'Scanning...';
    btn.disabled = true;
    
    try {
        // Switch to results tab immediately to show we are working
        switchTab('scan-results');
        
        // Determine Endpoint
        const endpoint = isAuto ? '/api/scan/ai' : '/api/scan/nmap';
        
        const response = await axios.post(endpoint, { target: target });
        const data = response.data;
        
        if (data.success) {
            if (isAuto) {
                showSaveToast('Mission Started (Background)');
                // Live updates will handle the rest
            } else {
                showSaveToast('Scan Completed');
                loadScanResults(); // Refresh table
            }
        } else {
            alert('Scan Failed: ' + (data.error || 'Unknown error'));
        }
    } catch (e) {
        alert('Error: ' + e.message);
    } finally {
        btn.textContent = originalText;
        btn.disabled = false;
    }
}

async function loadScanResults() {
    const tbody = document.getElementById('scan-results-body');
    if (!tbody) return;
    
    try {
        const response = await axios.get('/api/scans');
        tbody.innerHTML = ''; // Clear current
        
        response.data.forEach(scan => {
            const row = document.createElement('tr');
            row.className = 'border-b border-gray-700 hover:bg-gray-800';
            row.innerHTML = `
                <td class="py-3 px-4">${scan.timestamp.split('T')[0]}</td>
                <td class="py-3 px-4 text-blue-400">${scan.target}</td>
                <td class="py-3 px-4">${scan.tool}</td>
                <td class="py-3 px-4">
                    <span class="px-2 py-1 rounded text-xs ${scan.status === 'Completed' ? 'bg-green-900 text-green-300' : 'bg-red-900 text-red-300'}">
                        ${scan.status}
                    </span>
                </td>
                <td class="py-3 px-4 text-right">
                    <button onclick="alert(\`${scan.output.replace(/`/g, '\\`')}\`)" class="text-gray-400 hover:text-white">View Log</button>
                </td>
            `;
            tbody.appendChild(row);
        });
    } catch (e) { console.error("Failed to load scans", e); }
}

async function loadVulnerabilities() {
    const container = document.getElementById('vuln-list');
    if (!container) return;
    
    try {
        const response = await axios.get('/api/vulnerabilities');
        container.innerHTML = '';
        
        response.data.forEach(vuln => {
            const card = document.createElement('div');
            card.className = 'bg-gray-800 p-4 rounded border-l-4 border-yellow-500 mb-3';
            card.innerHTML = `
                <div class="flex justify-between items-start">
                    <div>
                        <h4 class="font-bold text-white">${vuln.title}</h4>
                        <p class="text-sm text-gray-400 mt-1">${vuln.description}</p>
                        <div class="mt-2 text-xs text-gray-500">Target: ${vuln.target} | Detected: ${vuln.timestamp.split('T')[0]}</div>
                    </div>
                    <span class="bg-yellow-900 text-yellow-200 text-xs px-2 py-1 rounded uppercase">${vuln.severity}</span>
                </div>
            `;
            container.appendChild(card);
        });
    } catch (e) { console.error("Failed to load vulns", e); }
}

async function loadReports() {
    const container = document.getElementById('reports-list');
    if (!container) return;
    
    try {
        const response = await axios.get('/api/reports');
        container.innerHTML = '';
        
        response.data.forEach(report => {
            const item = document.createElement('div');
            item.className = 'flex items-center justify-between bg-gray-800 p-4 rounded mb-2';
            item.innerHTML = `
                <div class="flex items-center">
                    <div class="bg-blue-900 p-2 rounded mr-3">📄</div>
                    <div>
                        <div class="font-bold text-white">${report.title}</div>
                        <div class="text-xs text-gray-500">${report.id} • ${report.timestamp.split('T')[0]}</div>
                    </div>
                </div>
                <button class="text-blue-400 hover:text-blue-300 text-sm">Download PDF</button>
            `;
            container.appendChild(item);
        });
    } catch (e) { console.error("Failed to load reports", e); }
}

async function generateReport() {
    try {
        await axios.post('/api/reports/generate');
        showSaveToast('Report Generated');
        loadReports();
    } catch (e) {
        alert('Failed to generate report');
    }
}
