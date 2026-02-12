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
    setupAutosave();
    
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
    try {
        await axios.post('/api/settings/tools', {
            nmap_enabled: document.getElementById('nmap-enabled').checked
        });
        if (!silent) alert('Settings Saved!');
        else showSaveToast('Tool Settings Saved');
        
        loadSettings();
    } catch (error) { 
        if (!silent) alert('Error: ' + error.message); 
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
